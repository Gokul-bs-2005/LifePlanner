import json
from datetime import date, datetime, timedelta
from collections import defaultdict
from typing import Dict, Any, List
from models import db
from models.planning import Task, DailySchedule, ScheduleActivity
from models.life import Goal, Habit, HabitRecord
from models.system import WeeklyReport
from services.finance_service import get_finance_summary


def get_life_insights(user_id: int) -> Dict[str, Any]:
    """Compute real database-backed analytics for Chart.js dashboards."""
    today = date.today()
    tasks = Task.query.filter_by(user_id=user_id).all()
    completed = [t for t in tasks if t.status == "Completed"]
    pending = [t for t in tasks if t.status in ("Pending", "In Progress")]
    overdue = [
        t for t in pending
        if t.due_date and t.due_date.replace(tzinfo=None) < datetime.now()
    ]
    postponed = [t for t in tasks if (t.postpone_count or 0) >= 2]

    # Last 7 days productivity trend
    daily_labels = []
    daily_completed = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        daily_labels.append(d.strftime("%a"))
        count = sum(
            1 for t in completed
            if t.completed_at and t.completed_at.date() == d
        )
        # Also count completed schedule activities on that day
        sched = DailySchedule.query.filter_by(user_id=user_id, schedule_date=d).first()
        if sched:
            count += sum(1 for a in sched.activities if a.status == "Completed")
        daily_completed.append(count)

    # Time distribution by category from tasks & today's schedule
    time_by_cat: Dict[str, int] = defaultdict(int)
    for t in tasks:
        time_by_cat[t.category or "Personal"] += int(t.estimated_minutes or 30)

    # Habit consistency
    habits = Habit.query.filter_by(user_id=user_id).all()
    habit_stats = []
    for h in habits:
        total_logs = len(h.records)
        done_logs = sum(1 for r in h.records if r.completed)
        rate = round((done_logs / total_logs) * 100, 1) if total_logs else (100.0 if h.current_streak > 0 else 0.0)
        habit_stats.append({
            "name": h.name,
            "current_streak": h.current_streak,
            "best_streak": h.best_streak,
            "consistency_pct": rate,
        })

    # Goal progress
    goals = Goal.query.filter_by(user_id=user_id).all()
    goal_stats = [
        {"title": g.title, "progress_pct": g.progress_pct, "horizon": g.horizon, "status": g.status}
        for g in goals
    ]

    # Finance summary
    finance = get_finance_summary(user_id)

    # Intelligent recommendations based on recorded data
    recommendations: List[str] = []
    if overdue:
        recommendations.append(
            f"You have {len(overdue)} overdue task(s). Prioritize '{overdue[0].title}' first."
        )
    if postponed:
        recommendations.append(
            f"'{postponed[0].title}' has been postponed {postponed[0].postpone_count} times — break it into 20-minute subtasks."
        )
    if goals:
        low_goals = [g for g in goals if g.progress_pct < 30 and g.status == "Active"]
        if low_goals:
            recommendations.append(
                f"Goal '{low_goals[0].title}' is at {low_goals[0].progress_pct}% — schedule a dedicated 45-minute block this week."
            )
    if not recommendations:
        recommendations.append("Great balance! Keep protecting your daily breaks and top-3 priorities.")

    total_tasks = len(tasks)
    completion_rate = round((len(completed) / total_tasks) * 100, 1) if total_tasks else 0.0

    return {
        "summary": {
            "total_tasks": total_tasks,
            "completed_tasks": len(completed),
            "pending_tasks": len(pending),
            "overdue_tasks": len(overdue),
            "completion_rate": completion_rate,
        },
        "daily_trend": {
            "labels": daily_labels,
            "completed_counts": daily_completed,
        },
        "time_distribution": dict(time_by_cat),
        "habits": habit_stats,
        "goals": goal_stats,
        "finance": finance,
        "repeatedly_postponed": [t.title for t in postponed],
        "recommendations": recommendations,
    }


def generate_weekly_life_review(user_id: int) -> Dict[str, Any]:
    """Generate and store a Weekly Life Review report."""
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    insights = get_life_insights(user_id)
    summary = insights["summary"]
    completed_count = summary["completed_tasks"]
    missed_count = summary["overdue_tasks"]
    score = summary["completion_rate"]

    report_body = {
        "what_was_completed": f"{completed_count} task(s) completed with {score}% overall completion.",
        "what_was_missed": f"{missed_count} overdue item(s) and {len(insights['repeatedly_postponed'])} repeatedly postponed task(s).",
        "what_improved": [h["name"] for h in insights["habits"] if h["current_streak"] >= 2] or ["Steady daily planning"],
        "needs_attention": insights["repeatedly_postponed"] + [
            g["title"] for g in insights["goals"] if g["progress_pct"] < 30
        ],
        "recommendations_next_week": insights["recommendations"],
    }

    wr = WeeklyReport(
        user_id=user_id,
        week_start=week_start,
        week_end=week_end,
        completed_count=completed_count,
        missed_count=missed_count,
        productivity_score=score,
        report_json=json.dumps(report_body),
    )
    db.session.add(wr)
    db.session.commit()
    return wr.to_dict()
