from datetime import date, datetime
from flask import Blueprint, render_template, jsonify, current_app
from routes import current_user, login_required
from models.planning import Task, DailySchedule, CalendarEvent, Reminder
from models.life import Habit
from models.system import Notification
from services.language_service import SUPPORTED_LANGUAGES, get_greeting
from services.decision_engine import analyze_human_situation, recommend_what_to_do_now
from services.task_service import get_prioritized_tasks

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@login_required
def index():
    user = current_user()
    prefs = user.preferences.to_dict() if user.preferences else {}
    return render_template(
        "index.html",
        user=user.to_dict(),
        prefs=prefs,
        languages=SUPPORTED_LANGUAGES,
        llm_configured=bool(current_app.config.get("LLM_API_KEY")),
    )


@main_bp.route("/api/briefing", methods=["GET"])
@login_required
def daily_briefing():
    user = current_user()
    prefs = user.preferences.to_dict() if user.preferences else {}
    lang = prefs.get("preferred_language", "en")
    hour = datetime.now().hour
    tod = "morning" if hour < 12 else ("afternoon" if hour < 17 else "evening")

    ranked = get_prioritized_tasks(user.id, energy_level=prefs.get("energy_level", "medium"))
    today = date.today()
    sched = DailySchedule.query.filter_by(user_id=user.id, schedule_date=today).first()
    acts = [a.to_dict() for a in sched.activities] if sched else []
    events = [e.to_dict() for e in CalendarEvent.query.filter_by(user_id=user.id).all()]
    habits = [h.to_dict() for h in Habit.query.filter_by(user_id=user.id).all()]
    reminders = Reminder.query.filter_by(user_id=user.id, is_completed=False).order_by(Reminder.remind_at).limit(5).all()
    unread_notifs = Notification.query.filter_by(user_id=user.id, is_read=False).count()

    situation = analyze_human_situation("", ranked, events, prefs)
    focus_now = recommend_what_to_do_now(ranked, acts, prefs)

    deadline_hours = {
        deadline["id"]: deadline["hours_left"]
        for deadline in situation["at_risk_deadlines"]
    }
    immediate_alerts = []
    for task in ranked:
        if task.get("status", "").lower() in {"completed", "skipped"}:
            continue
        hours_left = deadline_hours.get(task["id"])
        is_critical = task.get("priority", "").lower() == "critical"
        is_due_soon = hours_left is not None and hours_left <= 24
        if is_critical or is_due_soon:
            reason = (
                "Overdue"
                if hours_left is not None and hours_left < 0
                else "Due within 24 hours"
                if is_due_soon
                else "Critical priority"
            )
            immediate_alerts.append({
                "id": task["id"],
                "title": task["title"],
                "priority": task.get("priority", "Medium"),
                "reason": reason,
            })

    completed_acts = sum(1 for a in acts if a["status"] == "Completed")
    progress_pct = round((completed_acts / len(acts)) * 100) if acts else 0

    return jsonify({
        "greeting": get_greeting(lang, user.full_name.split()[0], tod),
        "today_date": today.strftime("%A, %B %d, %Y"),
        "top_priorities": ranked[:3],
        "upcoming_deadlines": situation["at_risk_deadlines"],
        "today_events": [e for e in events if e["start_datetime"].startswith(today.isoformat())],
        "pending_tasks": ranked[:8],
        "schedule": sched.to_dict() if sched else {"schedule_date": today.isoformat(), "activities": []},
        "habits": habits,
        "reminders": [r.to_dict() for r in reminders],
        "available_time": situation["available_time"],
        "focus_activity": focus_now,
        "immediate_alerts": immediate_alerts,
        "progress_pct": progress_pct,
        "unread_notifications": unread_notifs,
        "findings": situation["findings"],
    })
