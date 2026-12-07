import secrets
from functools import wraps
from flask import session, redirect, url_for, jsonify, request, current_app
from models.user import User


def get_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def validate_csrf() -> bool:
    if not current_app.config.get("WTF_CSRF_ENABLED", True):
        return True
    token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
    return bool(token and session.get("csrf_token") and secrets.compare_digest(token, session["csrf_token"]))


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return User.query.get(uid)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("auth.login"))
        return fn(*args, **kwargs)

    return wrapper
