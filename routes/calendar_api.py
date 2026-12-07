from datetime import datetime
from flask import Blueprint, request, jsonify
from models import db
from models.planning import CalendarEvent, Reminder
from routes import current_user, login_required, validate_csrf
from services.calendar_service import create_calendar_event, create_user_reminder

calendar_bp = Blueprint("calendar", __name__)


@calendar_bp.route("/api/calendar/events", methods=["GET", "POST"])
@login_required
def events_collection():
    user = current_user()
    if request.method == "GET":
        events = (
            CalendarEvent.query.filter_by(user_id=user.id)
            .order_by(CalendarEvent.start_datetime)
            .all()
        )
        reminders = (
            Reminder.query.filter_by(user_id=user.id)
            .order_by(Reminder.remind_at)
            .all()
        )
        return jsonify({
            "events": [e.to_dict() for e in events],
            "reminders": [r.to_dict() for r in reminders],
        })

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title or not data.get("start_datetime") or not data.get("end_datetime"):
        return jsonify({"error": "Title, start_datetime, and end_datetime are required."}), 400

    start_dt = datetime.fromisoformat(str(data["start_datetime"]).replace("Z", ""))
    end_dt = datetime.fromisoformat(str(data["end_datetime"]).replace("Z", ""))
    if end_dt <= start_dt:
        return jsonify({"error": "End time must be after start time."}), 400

    res = create_calendar_event(
        user_id=user.id,
        title=title,
        start_dt=start_dt,
        end_dt=end_dt,
        event_type=data.get("event_type", "Event"),
        description=data.get("description", ""),
        location=data.get("location", ""),
        is_recurring=bool(data.get("is_recurring", False)),
        recurrence_rule=data.get("recurrence_rule", ""),
    )
    return jsonify(res), 201


@calendar_bp.route("/api/calendar/events/<int:event_id>", methods=["DELETE"])
@login_required
def delete_event(event_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    ev = CalendarEvent.query.filter_by(user_id=user.id, id=event_id).first()
    if not ev:
        return jsonify({"error": "Event not found."}), 404
    db.session.delete(ev)
    db.session.commit()
    return jsonify({"success": True})


@calendar_bp.route("/api/reminders", methods=["POST"])
@login_required
def add_reminder():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title or not data.get("remind_at"):
        return jsonify({"error": "Title and remind_at are required."}), 400
    dt = datetime.fromisoformat(str(data["remind_at"]).replace("Z", ""))
    rem = create_user_reminder(user.id, title, dt, data.get("message", ""))
    return jsonify({"reminder": rem.to_dict()}), 201


@calendar_bp.route("/api/reminders/<int:rem_id>/complete", methods=["POST"])
@login_required
def complete_reminder(rem_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    rem = Reminder.query.filter_by(user_id=user.id, id=rem_id).first()
    if not rem:
        return jsonify({"error": "Reminder not found."}), 404
    rem.is_completed = True
    db.session.commit()
    return jsonify({"reminder": rem.to_dict()})
