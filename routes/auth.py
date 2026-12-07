import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from models import db
from models.user import User, UserPreferences, UserMemory
from routes import current_user, login_required, validate_csrf
from tools.agent_tools import update_user_preferences

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("auth/register.html")

    if not validate_csrf():
        flash("Invalid security token. Please refresh and try again.", "danger")
        return redirect(url_for("auth.register"))

    full_name = (request.form.get("full_name") or "").strip()
    username = (request.form.get("username") or "").strip().lower()
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    occupation = (request.form.get("occupation") or "Student").strip()
    preferred_language = request.form.get("preferred_language") or "en"

    if not full_name or not username or not email or len(password) < 6:
        flash("All fields are required and password must be at least 6 characters.", "danger")
        return redirect(url_for("auth.register"))

    if User.query.filter((User.email == email) | (User.username == username)).first():
        flash("An account with that email or username already exists.", "warning")
        return redirect(url_for("auth.register"))

    user = User(full_name=full_name, username=username, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    prefs = UserPreferences(
        user_id=user.id,
        occupation=occupation,
        preferred_language=preferred_language,
    )
    db.session.add(prefs)
    db.session.commit()

    session["user_id"] = user.id
    session.permanent = True
    flash("Welcome to LifePilot AI!", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth/login.html")

    if not validate_csrf():
        flash("Invalid security token. Please refresh and try again.", "danger")
        return redirect(url_for("auth.login"))

    identifier = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    user = User.query.filter((User.email == identifier) | (User.username == identifier)).first()

    if not user or not user.check_password(password):
        flash("Invalid email/username or password.", "danger")
        return redirect(url_for("auth.login"))

    session["user_id"] = user.id
    session.permanent = True
    return redirect(url_for("main.index"))


@auth_bp.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "GET":
        return render_template("auth/forgot_password.html", reset_token=None)

    if not validate_csrf():
        flash("Invalid security token.", "danger")
        return redirect(url_for("auth.forgot_password"))

    email = (request.form.get("email") or "").strip().lower()
    token_input = (request.form.get("reset_token") or "").strip()
    new_password = request.form.get("new_password") or ""

    if token_input and new_password:
        user = User.query.filter_by(email=email, reset_token=token_input).first()
        if not user or not user.reset_token_expiry or user.reset_token_expiry < datetime.now(timezone.utc).replace(tzinfo=None):
            flash("Invalid or expired reset token.", "danger")
            return redirect(url_for("auth.forgot_password"))
        if len(new_password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return redirect(url_for("auth.forgot_password"))
        user.set_password(new_password)
        user.reset_token = None
        user.reset_token_expiry = None
        db.session.commit()
        flash("Password updated! You can now sign in.", "success")
        return redirect(url_for("auth.login"))

    user = User.query.filter_by(email=email).first()
    if not user:
        flash("If that email exists, a reset code has been generated.", "info")
        return render_template("auth/forgot_password.html", reset_token=None)

    token = secrets.token_urlsafe(12)
    user.reset_token = token
    user.reset_token_expiry = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)
    db.session.commit()
    flash("Local reset code generated (valid 30 minutes). Enter it below with your new password.", "success")
    return render_template("auth/forgot_password.html", reset_token=token, email=email)


@auth_bp.route("/api/profile", methods=["GET", "PUT"])
@login_required
def api_profile():
    user = current_user()
    if request.method == "GET":
        prefs = user.preferences.to_dict() if user.preferences else {}
        return jsonify({"user": user.to_dict(), "preferences": prefs})

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    if data.get("full_name"):
        user.full_name = data["full_name"].strip()
        db.session.commit()
    prefs_res = update_user_preferences(user.id, **data)
    return jsonify({"user": user.to_dict(), "preferences": prefs_res["preferences"]})


@auth_bp.route("/api/memories", methods=["GET", "POST"])
@login_required
def api_memories():
    user = current_user()
    if request.method == "GET":
        rows = UserMemory.query.filter_by(user_id=user.id).order_by(UserMemory.updated_at.desc()).all()
        return jsonify({"memories": [m.to_dict() for m in rows]})

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    key = (data.get("key") or "").strip()
    value = (data.get("value") or "").strip()
    category = (data.get("category") or "general").strip()
    if not key or not value:
        return jsonify({"error": "Key and value are required."}), 400
    mem = UserMemory(user_id=user.id, key=key, value=value, category=category)
    db.session.add(mem)
    db.session.commit()
    return jsonify({"memory": mem.to_dict()}), 201


@auth_bp.route("/api/memories/<int:mem_id>", methods=["PUT", "DELETE"])
@login_required
def api_memory_item(mem_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    mem = UserMemory.query.filter_by(user_id=user.id, id=mem_id).first()
    if not mem:
        return jsonify({"error": "Memory not found."}), 404
    if request.method == "DELETE":
        db.session.delete(mem)
        db.session.commit()
        return jsonify({"success": True})
    data = request.get_json(silent=True) or {}
    if "value" in data:
        mem.value = str(data["value"]).strip()
    if "category" in data:
        mem.category = str(data["category"]).strip()
    db.session.commit()
    return jsonify({"memory": mem.to_dict()})
