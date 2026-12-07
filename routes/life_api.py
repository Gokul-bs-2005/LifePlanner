import json
from datetime import date
from flask import Blueprint, request, jsonify
from models import db
from models.life import Goal, Habit, Income, Expense, Budget
from models.system import Notification, WeeklyReport
from routes import current_user, login_required, validate_csrf
from services.analytics_service import get_life_insights, generate_weekly_life_review
from services.finance_service import get_finance_summary
from tools import agent_tools

life_bp = Blueprint("life", __name__)


@life_bp.route("/api/goals", methods=["GET", "POST"])
@login_required
def goals_collection():
    user = current_user()
    if request.method == "GET":
        rows = Goal.query.filter_by(user_id=user.id).order_by(Goal.created_at.desc()).all()
        return jsonify({"goals": [g.to_dict() for g in rows]})

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Goal title is required."}), 400
    td = date.fromisoformat(data["target_date"]) if data.get("target_date") else None
    goal = Goal(
        user_id=user.id,
        title=title,
        description=data.get("description", ""),
        horizon=data.get("horizon", "Monthly"),
        category=data.get("category", "Personal"),
        milestones_json=json.dumps(data.get("milestones") or []),
        progress_pct=int(data.get("progress_pct") or 0),
        target_date=td,
    )
    db.session.add(goal)
    db.session.commit()
    return jsonify({"goal": goal.to_dict()}), 201


@life_bp.route("/api/goals/<int:goal_id>", methods=["PATCH", "DELETE"])
@login_required
def goal_item(goal_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    goal = Goal.query.filter_by(user_id=user.id, id=goal_id).first()
    if not goal:
        return jsonify({"error": "Goal not found."}), 404
    if request.method == "DELETE":
        db.session.delete(goal)
        db.session.commit()
        return jsonify({"success": True})
    data = request.get_json(silent=True) or {}
    for f in ("title", "description", "horizon", "category", "progress_pct", "status"):
        if f in data and data[f] is not None:
            setattr(goal, f, data[f])
    if "milestones" in data:
        goal.milestones_json = json.dumps(data["milestones"])
    db.session.commit()
    return jsonify({"goal": goal.to_dict()})


@life_bp.route("/api/habits", methods=["GET", "POST"])
@login_required
def habits_collection():
    user = current_user()
    if request.method == "GET":
        rows = Habit.query.filter_by(user_id=user.id).order_by(Habit.created_at.desc()).all()
        return jsonify({"habits": [h.to_dict() for h in rows]})

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Habit name is required."}), 400
    h = Habit(
        user_id=user.id,
        name=name,
        frequency=data.get("frequency", "daily"),
        preferred_time=data.get("preferred_time", "07:00"),
        target_minutes=int(data.get("target_minutes") or 30),
    )
    db.session.add(h)
    db.session.commit()
    return jsonify({"habit": h.to_dict()}), 201


@life_bp.route("/api/habits/<int:habit_id>/checkin", methods=["POST"])
@login_required
def checkin_habit(habit_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    res = agent_tools.track_habit(user.id, habit_id)
    return jsonify(res)


@life_bp.route("/api/habits/<int:habit_id>", methods=["DELETE"])
@login_required
def delete_habit(habit_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    h = Habit.query.filter_by(user_id=user.id, id=habit_id).first()
    if not h:
        return jsonify({"error": "Habit not found."}), 404
    db.session.delete(h)
    db.session.commit()
    return jsonify({"success": True})


@life_bp.route("/api/finance", methods=["GET"])
@login_required
def finance_dashboard():
    user = current_user()
    month_year = request.args.get("month_year", "")
    return jsonify(get_finance_summary(user.id, month_year))


@life_bp.route("/api/finance/income", methods=["POST"])
@login_required
def add_income():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    source = (data.get("source") or "").strip()
    amount = float(data.get("amount") or 0)
    if not source or amount <= 0:
        return jsonify({"error": "Valid source and positive amount required."}), 400
    inc = Income(
        user_id=user.id,
        source=source,
        amount=amount,
        income_date=date.fromisoformat(data["income_date"]) if data.get("income_date") else date.today(),
        notes=data.get("notes", ""),
    )
    db.session.add(inc)
    db.session.commit()
    return jsonify({"income": inc.to_dict()}), 201


@life_bp.route("/api/finance/expense", methods=["POST"])
@login_required
def add_expense():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    amount = float(data.get("amount") or 0)
    if not title or amount <= 0:
        return jsonify({"error": "Valid title and positive amount required."}), 400
    exp = Expense(
        user_id=user.id,
        title=title,
        category=data.get("category", "General"),
        amount=amount,
        expense_date=date.fromisoformat(data["expense_date"]) if data.get("expense_date") else date.today(),
        notes=data.get("notes", ""),
    )
    db.session.add(exp)
    db.session.commit()
    return jsonify({"expense": exp.to_dict()}), 201


@life_bp.route("/api/finance/budget", methods=["POST"])
@login_required
def set_budget():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    category = (data.get("category") or "General").strip()
    limit = float(data.get("monthly_limit") or 0)
    month_year = data.get("month_year") or date.today().strftime("%Y-%m")
    if limit <= 0:
        return jsonify({"error": "Monthly limit must be positive."}), 400
    b = Budget.query.filter_by(user_id=user.id, category=category, month_year=month_year).first()
    if b:
        b.monthly_limit = limit
        b.savings_target = float(data.get("savings_target") or b.savings_target)
    else:
        b = Budget(
            user_id=user.id,
            category=category,
            monthly_limit=limit,
            savings_target=float(data.get("savings_target") or 0),
            month_year=month_year,
        )
        db.session.add(b)
    db.session.commit()
    return jsonify({"budget": b.to_dict()}), 201


@life_bp.route("/api/insights", methods=["GET"])
@login_required
def insights():
    user = current_user()
    return jsonify(get_life_insights(user.id))


@life_bp.route("/api/weekly-review", methods=["GET", "POST"])
@login_required
def weekly_review():
    user = current_user()
    if request.method == "POST":
        if not validate_csrf():
            return jsonify({"error": "Invalid CSRF token"}), 403
        return jsonify({"report": generate_weekly_life_review(user.id)}), 201
    latest = WeeklyReport.query.filter_by(user_id=user.id).order_by(WeeklyReport.created_at.desc()).first()
    if not latest:
        return jsonify({"report": generate_weekly_life_review(user.id)})
    return jsonify({"report": latest.to_dict()})


@life_bp.route("/api/notifications", methods=["GET", "POST"])
@login_required
def notifications():
    user = current_user()
    if request.method == "GET":
        rows = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(20).all()
        return jsonify({"notifications": [n.to_dict() for n in rows]})
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"success": True})
