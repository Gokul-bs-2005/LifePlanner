import json
from datetime import datetime, date, timedelta
from typing import Dict, Any, Optional, List
from models import db
from models.user import UserPreferences
from models.chat import AgentAction
from models.planning import Task, DailySchedule, ScheduleActivity, CalendarEvent
from models.life import Goal, Habit, HabitRecord
from models.system import Notification
from services.task_service import create_user_task, get_prioritized_tasks, complete_user_task
from services.calendar_service import create_user_reminder
from services.planner_engine import generate_daily_plan_blocks, reschedule_missed_task
from services.decision_engine import calculate_available_minutes, parse_hhmm
from services.analytics_service import get_life_insights, generate_weekly_life_review
from services.finance_service import get_finance_summary


def _log_action(
    user_id: int,
    tool_name: str,
    args: dict,
    result: dict,
    status: str = "executed",
    requires_confirmation: bool = False,
    conversation_id: Optional[int] = None,
) -> AgentAction:
    entry = AgentAction(
        user_id=user_id,
        conversation_id=conversation_id,
        tool_name=tool_name,
        arguments_json=json.dumps(args, default=str),
        result_json=json.dumps(result, default=str),
        status=status,
        requires_confirmation=requires_confirmation,
    )
    db.session.add(entry)
    db.session.commit()
    return entry


def create_task(user_id: int, title: str, priority: str = "Medium", category: str = "Personal",
                due_date: Optional[str] = None, estimated_minutes: int = 45, description: str = "") -> Dict[str, Any]:
    parsed_due = None
    if due_date:
        try:
            parsed_due = datetime.fromisoformat(due_date.replace("Z", ""))
        except Exception:
            parsed_due = None
    task = create_user_task(
        user_id=user_id,
        title=title,
        description=description,
        category=category,
        priority=priority,
        due_date=parsed_due,
        estimated_minutes=estimated_minutes,
    )
    res = {"success": True, "task": task.to_dict(), "message": f"Created task '{task.title}' ({task.priority} priority)."}
    _log_action(user_id, "create_task", {"title": title, "priority": priority, "category": category}, res)
    return res


def update_task(user_id: int, task_id: int, **updates) -> Dict[str, Any]:
    task = Task.query.filter_by(user_id=user_id, id=task_id).first()
    if not task:
        res = {"success": False, "error": "Task not found."}
        _log_action(user_id, "update_task", {"task_id": task_id, **updates}, res, status="failed")
        return res
    for field in ("title", "description", "category", "priority", "status", "estimated_minutes", "completion_pct"):
        if field in updates and updates[field] is not None:
            setattr(task, field, updates[field])
    db.session.commit()
    res = {"success": True, "task": task.to_dict(), "message": f"Updated task '{task.title}'."}
    _log_action(user_id, "update_task", {"task_id": task_id, **updates}, res)
    return res


def delete_task(user_id: int, task_id: int, confirmed: bool = False) -> Dict[str, Any]:
    task = Task.query.filter_by(user_id=user_id, id=task_id).first()
    if not task:
        return {"success": False, "error": "Task not found."}
    if not confirmed:
        res = {
            "success": False,
            "requires_confirmation": True,
            "message": f"Please confirm deletion of task '{task.title}'.",
            "task_id": task.id,
        }
        _log_action(user_id, "delete_task", {"task_id": task_id}, res, status="pending_confirmation", requires_confirmation=True)
        return res
    title = task.title
    db.session.delete(task)
    db.session.commit()
    res = {"success": True, "message": f"Deleted task '{title}'."}
    _log_action(user_id, "delete_task", {"task_id": task_id, "confirmed": True}, res)
    return res


def complete_task(user_id: int, task_id: int) -> Dict[str, Any]:
    task = complete_user_task(user_id, task_id)
    if not task:
        return {"success": False, "error": "Task not found."}
    res = {"success": True, "task": task.to_dict(), "message": f"Marked '{task.title}' as Completed."}
    _log_action(user_id, "complete_task", {"task_id": task_id}, res)
    return res


def create_daily_plan(user_id: int, target_date: Optional[str] = None, mode: str = "Standard") -> Dict[str, Any]:
    d = date.fromisoformat(target_date) if target_date else date.today()
    prefs_obj = UserPreferences.query.filter_by(user_id=user_id).first()
    prefs = prefs_obj.to_dict() if prefs_obj else {}
    tasks = [t.to_dict() for t in Task.query.filter_by(user_id=user_id).all()]
    events = [e.to_dict() for e in CalendarEvent.query.filter_by(user_id=user_id).all()]
    habits = [h.to_dict() for h in Habit.query.filter_by(user_id=user_id).all()]

    blocks = generate_daily_plan_blocks(d, prefs, tasks, events, habits, mode=mode)

    existing = DailySchedule.query.filter_by(user_id=user_id, schedule_date=d).first()
    if existing:
        ScheduleActivity.query.filter_by(schedule_id=existing.id).delete()
        existing.mode = mode
        existing.summary = f"Personalized {mode} schedule for {d.isoformat()}"
        sched = existing
    else:
        sched = DailySchedule(
            user_id=user_id,
            schedule_date=d,
            mode=mode,
            summary=f"Personalized {mode} schedule for {d.isoformat()}",
        )
        db.session.add(sched)
        db.session.flush()

    for b in blocks:
        db.session.add(ScheduleActivity(schedule_id=sched.id, **b))
    db.session.commit()

    res = {"success": True, "schedule": sched.to_dict(), "message": f"Generated {mode} daily plan for {d.isoformat()}."}
    _log_action(user_id, "create_daily_plan", {"target_date": d.isoformat(), "mode": mode}, {"schedule_id": sched.id})
    return res


def create_weekly_plan(user_id: int, start_date: Optional[str] = None) -> Dict[str, Any]:
    start = date.fromisoformat(start_date) if start_date else date.today()
    plans = []
    for offset in range(7):
        d = start + timedelta(days=offset)
        day_res = create_daily_plan(user_id, target_date=d.isoformat())
        plans.append(day_res["schedule"])
    res = {"success": True, "days_planned": len(plans), "plans": plans, "message": f"Generated 7-day weekly plan starting {start.isoformat()}."}
    _log_action(user_id, "create_weekly_plan", {"start_date": start.isoformat()}, {"days_planned": len(plans)})
    return res


def reschedule_task(user_id: int, task_title_or_id: Any, new_time: Optional[str] = None) -> Dict[str, Any]:
    today = date.today()
    sched = DailySchedule.query.filter_by(user_id=user_id, schedule_date=today).first()
    task = None
    if isinstance(task_title_or_id, int) or (isinstance(task_title_or_id, str) and task_title_or_id.isdigit()):
        task = Task.query.filter_by(user_id=user_id, id=int(task_title_or_id)).first()
    if not task and isinstance(task_title_or_id, str):
        task = Task.query.filter(
            Task.user_id == user_id, Task.title.ilike(f"%{task_title_or_id}%")
        ).first()

    if not sched:
        create_daily_plan(user_id)
        sched = DailySchedule.query.filter_by(user_id=user_id, schedule_date=today).first()

    blocks = [a.to_dict() for a in sched.activities] if sched else []

    if new_time and sched:
        # Try moving an existing activity matching task_title_or_id to new_time
        target_act = None
        q = str(task_title_or_id).lower()
        for a in sched.activities:
            if (task and a.task_id == task.id) or q in a.title.lower():
                target_act = a
                break
        if target_act:
            dur = max(15, parse_hhmm(target_act.end_time) - parse_hhmm(target_act.start_time))
            s_m = parse_hhmm(new_time)
            e_m = s_m + dur
            target_act.start_time = f"{s_m // 60:02d}:{s_m % 60:02d}"
            target_act.end_time = f"{e_m // 60:02d}:{e_m % 60:02d}"
            db.session.commit()
            res = {"success": True, "message": f"Moved '{target_act.title}' to {target_act.start_time}–{target_act.end_time}.", "schedule": sched.to_dict()}
            _log_action(user_id, "reschedule_task", {"target": task_title_or_id, "new_time": new_time}, res)
            return res

    task_dict = task.to_dict() if task else {"title": str(task_title_or_id), "estimated_minutes": 45}
    prefs_obj = UserPreferences.query.filter_by(user_id=user_id).first()
    sleep_time = prefs_obj.sleep_time if prefs_obj else "22:30"
    proposal = reschedule_missed_task(task_dict, blocks, sleep_time=sleep_time)
    if task:
        task.postpone_count = (task.postpone_count or 0) + 1
        db.session.commit()
    res = {"success": True, "proposal": proposal, "message": proposal["message"]}
    _log_action(user_id, "reschedule_task", {"target": task_title_or_id}, proposal)
    return res


def prioritize_tasks(user_id: int) -> Dict[str, Any]:
    prefs_obj = UserPreferences.query.filter_by(user_id=user_id).first()
    energy = prefs_obj.energy_level if prefs_obj else "medium"
    ranked = get_prioritized_tasks(user_id, energy_level=energy)
    res = {"success": True, "tasks": ranked, "message": f"Prioritized {len(ranked)} pending task(s)."}
    _log_action(user_id, "prioritize_tasks", {}, {"count": len(ranked)})
    return res


def analyze_deadlines(user_id: int) -> Dict[str, Any]:
    now = datetime.now()
    pending = Task.query.filter(
        Task.user_id == user_id, Task.status.notin_(["Completed", "Skipped"]), Task.due_date.isnot(None)
    ).order_by(Task.due_date).all()
    at_risk = []
    upcoming = []
    for t in pending:
        due = t.due_date.replace(tzinfo=None)
        hours_left = round((due - now).total_seconds() / 3600.0, 1)
        item = {"id": t.id, "title": t.title, "due_date": t.due_date.isoformat(), "hours_left": hours_left, "estimated_minutes": t.estimated_minutes}
        if hours_left <= 48:
            at_risk.append(item)
        else:
            upcoming.append(item)
    res = {"success": True, "at_risk": at_risk, "upcoming": upcoming, "message": f"Found {len(at_risk)} deadline(s) due within 48 hours."}
    _log_action(user_id, "analyze_deadlines", {}, {"at_risk_count": len(at_risk)})
    return res


def create_reminder(user_id: int, title: str, remind_at: str, message: str = "") -> Dict[str, Any]:
    try:
        dt = datetime.fromisoformat(remind_at.replace("Z", ""))
    except Exception:
        dt = datetime.now() + timedelta(hours=1)
    rem = create_user_reminder(user_id, title, dt, message)
    db.session.add(Notification(
        user_id=user_id,
        title=f"Reminder Set: {rem.title}",
        message=f"Scheduled for {dt.strftime('%Y-%m-%d %I:%M %p')}",
        notif_type="reminder",
    ))
    db.session.commit()
    res = {"success": True, "reminder": rem.to_dict(), "message": f"Reminder '{rem.title}' set for {dt.strftime('%b %d, %I:%M %p')}."}
    _log_action(user_id, "create_reminder", {"title": title, "remind_at": dt.isoformat()}, res)
    return res


def update_user_preferences(user_id: int, **updates) -> Dict[str, Any]:
    prefs = UserPreferences.query.filter_by(user_id=user_id).first()
    if not prefs:
        prefs = UserPreferences(user_id=user_id)
        db.session.add(prefs)
    allowed = {
        "preferred_language", "timezone", "theme", "occupation", "age_group",
        "wake_time", "sleep_time", "work_start", "work_end", "daily_travel_minutes",
        "preferred_work_style", "energy_level", "emergency_mode", "voice_enabled", "auto_speak",
    }
    for k, v in updates.items():
        if k in allowed and v is not None:
            setattr(prefs, k, v)
    if "life_modes" in updates and isinstance(updates["life_modes"], list):
        prefs.life_modes = json.dumps(updates["life_modes"])
    db.session.commit()
    res = {"success": True, "preferences": prefs.to_dict(), "message": "Updated your personal preferences."}
    _log_action(user_id, "update_user_preferences", updates, {"updated": list(updates.keys())})
    return res


def track_habit(user_id: int, habit_name_or_id: Any) -> Dict[str, Any]:
    habit = None
    if isinstance(habit_name_or_id, int) or (isinstance(habit_name_or_id, str) and habit_name_or_id.isdigit()):
        habit = Habit.query.filter_by(user_id=user_id, id=int(habit_name_or_id)).first()
    if not habit and isinstance(habit_name_or_id, str):
        habit = Habit.query.filter(Habit.user_id == user_id, Habit.name.ilike(f"%{habit_name_or_id}%")).first()
    if not habit:
        habit = Habit(user_id=user_id, name=str(habit_name_or_id).strip() or "Daily Habit")
        db.session.add(habit)
        db.session.flush()

    today = date.today()
    rec = HabitRecord.query.filter_by(habit_id=habit.id, record_date=today).first()
    if not rec:
        rec = HabitRecord(habit_id=habit.id, record_date=today, completed=True)
        db.session.add(rec)
        habit.current_streak = (habit.current_streak or 0) + 1
        habit.best_streak = max(habit.best_streak or 0, habit.current_streak)
    db.session.commit()
    res = {"success": True, "habit": habit.to_dict(), "message": f"Checked in '{habit.name}' (streak: {habit.current_streak} days)."}
    _log_action(user_id, "track_habit", {"habit": habit.name}, res)
    return res


def calculate_available_time(user_id: int, target_date: Optional[str] = None) -> Dict[str, Any]:
    d = date.fromisoformat(target_date) if target_date else date.today()
    prefs_obj = UserPreferences.query.filter_by(user_id=user_id).first()
    prefs = prefs_obj.to_dict() if prefs_obj else {}
    events = CalendarEvent.query.filter_by(user_id=user_id).all()
    fixed = []
    for ev in events:
        if ev.start_datetime.date() == d:
            fixed.append({
                "start_minutes": ev.start_datetime.hour * 60 + ev.start_datetime.minute,
                "end_minutes": ev.end_datetime.hour * 60 + ev.end_datetime.minute,
            })
    avail = calculate_available_minutes(
        wake_time=prefs.get("wake_time", "06:30"),
        sleep_time=prefs.get("sleep_time", "22:30"),
        fixed_events=fixed,
        travel_minutes=int(prefs.get("daily_travel_minutes") or 30),
    )
    res = {"success": True, "date": d.isoformat(), **avail}
    _log_action(user_id, "calculate_available_time", {"date": d.isoformat()}, avail)
    return res


def generate_progress_report(user_id: int, include_weekly_review: bool = False) -> Dict[str, Any]:
    insights = get_life_insights(user_id)
    weekly = generate_weekly_life_review(user_id) if include_weekly_review else None
    res = {"success": True, "insights": insights, "weekly_review": weekly}
    _log_action(user_id, "generate_progress_report", {"include_weekly_review": include_weekly_review}, {"completion_rate": insights["summary"]["completion_rate"]})
    return res


def analyze_expenses(user_id: int, month_year: str = "") -> Dict[str, Any]:
    summary = get_finance_summary(user_id, month_year)
    res = {"success": True, **summary}
    _log_action(user_id, "analyze_expenses", {"month_year": month_year}, {"total_expense": summary["total_expense"]})
    return res


def create_goal(user_id: int, title: str, horizon: str = "Monthly", category: str = "Personal",
                target_date: Optional[str] = None, description: str = "") -> Dict[str, Any]:
    td = None
    if target_date:
        try:
            td = date.fromisoformat(target_date)
        except Exception:
            td = None
    goal = Goal(
        user_id=user_id,
        title=title.strip(),
        description=description.strip(),
        horizon=horizon,
        category=category,
        target_date=td,
    )
    db.session.add(goal)
    db.session.commit()
    res = {"success": True, "goal": goal.to_dict(), "message": f"Created {horizon} goal '{goal.title}'."}
    _log_action(user_id, "create_goal", {"title": title, "horizon": horizon}, res)
    return res


TOOL_REGISTRY = {
    "create_task": create_task,
    "update_task": update_task,
    "delete_task": delete_task,
    "complete_task": complete_task,
    "create_daily_plan": create_daily_plan,
    "create_weekly_plan": create_weekly_plan,
    "reschedule_task": reschedule_task,
    "prioritize_tasks": prioritize_tasks,
    "analyze_deadlines": analyze_deadlines,
    "create_reminder": create_reminder,
    "update_user_preferences": update_user_preferences,
    "track_habit": track_habit,
    "calculate_available_time": calculate_available_time,
    "generate_progress_report": generate_progress_report,
    "analyze_expenses": analyze_expenses,
    "create_goal": create_goal,
}
