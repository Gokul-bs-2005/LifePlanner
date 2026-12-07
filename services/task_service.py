from datetime import datetime, date, timezone
from typing import Optional, List, Dict, Any
from models import db
from models.planning import Task, Subtask
from services.decision_engine import score_task


def create_user_task(
    user_id: int,
    title: str,
    description: str = "",
    category: str = "Personal",
    priority: str = "Medium",
    due_date: Optional[datetime] = None,
    start_date: Optional[date] = None,
    estimated_minutes: int = 45,
    is_recurring: bool = False,
    recurrence_rule: str = "",
    depends_on_task_id: Optional[int] = None,
    is_flexible: bool = True,
    subtasks: Optional[List[str]] = None,
) -> Task:
    task = Task(
        user_id=user_id,
        title=title.strip(),
        description=description.strip(),
        category=category,
        priority=priority,
        due_date=due_date,
        start_date=start_date,
        estimated_minutes=max(5, int(estimated_minutes or 45)),
        is_recurring=is_recurring,
        recurrence_rule=recurrence_rule,
        depends_on_task_id=depends_on_task_id,
        is_flexible=is_flexible,
    )
    db.session.add(task)
    db.session.flush()
    for st_title in subtasks or []:
        if st_title and st_title.strip():
            db.session.add(Subtask(task_id=task.id, title=st_title.strip()))
    db.session.commit()
    return task


def get_prioritized_tasks(user_id: int, energy_level: str = "medium") -> List[Dict[str, Any]]:
    tasks = Task.query.filter_by(user_id=user_id).filter(Task.status != "Completed").all()
    completed_ids = {
        t.id for t in Task.query.filter_by(user_id=user_id, status="Completed").all()
    }
    now = datetime.now()
    enriched = []
    for t in tasks:
        d = t.to_dict()
        d["depends_on_incomplete"] = bool(
            t.depends_on_task_id and t.depends_on_task_id not in completed_ids
        )
        scoring = score_task(d, now=now, energy_level=energy_level)
        d["ai_score"] = scoring["score"]
        d["ai_reason"] = scoring["reason"]
        enriched.append(d)
    enriched.sort(key=lambda x: x["ai_score"], reverse=True)
    return enriched


def complete_user_task(user_id: int, task_id: int) -> Optional[Task]:
    task = Task.query.filter_by(user_id=user_id, id=task_id).first()
    if not task:
        return None
    task.status = "Completed"
    task.completion_pct = 100
    task.completed_at = datetime.now(timezone.utc)
    for st in task.subtasks:
        st.is_completed = True
    db.session.commit()
    return task
