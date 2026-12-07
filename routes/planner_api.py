from datetime import date, timedelta
from flask import Blueprint, request, jsonify
from models import db
from models.planning import DailySchedule, ScheduleActivity
from routes import current_user, login_required, validate_csrf
from tools import agent_tools

planner_bp = Blueprint("planner", __name__)


@planner_bp.route("/api/planner/daily", methods=["GET"])
@login_required
def get_daily_plan():
    user = current_user()
    d_str = request.args.get("date") or date.today().isoformat()
    d = date.fromisoformat(d_str)
    sched = DailySchedule.query.filter_by(user_id=user.id, schedule_date=d).first()
    if not sched:
        return jsonify({"schedule": {
            "schedule_date": d.isoformat(),
            "summary": "Custom Schedule",
            "mode": "Custom",
            "is_approved": True,
            "activities": [],
        }})
    return jsonify({"schedule": sched.to_dict()})


@planner_bp.route("/api/planner/generate", methods=["POST"])
@login_required
def generate_plan():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    horizon = data.get("horizon", "daily")  # daily | weekly | monthly
    mode = data.get("mode", "Standard")
    target_date = data.get("date") or date.today().isoformat()

    if horizon == "weekly":
        res = agent_tools.create_weekly_plan(user.id, start_date=target_date)
        return jsonify(res)
    if horizon == "monthly":
        start = date.fromisoformat(target_date)
        plans = []
        for i in range(30):
            d = start + timedelta(days=i)
            r = agent_tools.create_daily_plan(user.id, target_date=d.isoformat(), mode=mode)
            plans.append({"date": d.isoformat(), "activity_count": len(r["schedule"]["activities"])})
        return jsonify({"success": True, "days_planned": 30, "plans": plans})

    res = agent_tools.create_daily_plan(user.id, target_date=target_date, mode=mode)
    return jsonify(res)


@planner_bp.route("/api/planner/activity", methods=["POST"])
@login_required
def add_schedule_activity():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    d = date.fromisoformat(data.get("date") or date.today().isoformat())
    sched = DailySchedule.query.filter_by(user_id=user.id, schedule_date=d).first()
    if not sched:
        sched = DailySchedule(user_id=user.id, schedule_date=d, summary="Custom Schedule")
        db.session.add(sched)
        db.session.flush()

    act = ScheduleActivity(
        schedule_id=sched.id,
        title=(data.get("title") or "New Activity").strip(),
        category=data.get("category", "Personal"),
        start_time=data.get("start_time", "16:00"),
        end_time=data.get("end_time", "17:00"),
        priority=data.get("priority", "Medium"),
        status="Pending",
        is_fixed=bool(data.get("is_fixed", False)),
    )
    db.session.add(act)
    db.session.commit()
    return jsonify({"activity": act.to_dict(), "schedule": sched.to_dict()}), 201


@planner_bp.route("/api/planner/activity/<int:act_id>", methods=["PATCH", "DELETE"])
@login_required
def update_schedule_activity(act_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    act = (
        ScheduleActivity.query.join(DailySchedule)
        .filter(ScheduleActivity.id == act_id, DailySchedule.user_id == user.id)
        .first()
    )
    if not act:
        return jsonify({"error": "Activity not found."}), 404

    if request.method == "DELETE":
        db.session.delete(act)
        db.session.commit()
        return jsonify({"success": True})

    data = request.get_json(silent=True) or {}
    for field in ("title", "start_time", "end_time", "priority", "status", "category", "notes", "sort_order"):
        if field in data and data[field] is not None:
            setattr(act, field, data[field])
    db.session.commit()
    return jsonify({"activity": act.to_dict()})
