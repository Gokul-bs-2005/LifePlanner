from datetime import datetime
from flask import Blueprint, request, jsonify
from models import db
from models.planning import Task, Subtask
from routes import current_user, login_required, validate_csrf
from services.task_service import create_user_task, get_prioritized_tasks, complete_user_task

tasks_bp = Blueprint("tasks", __name__)


@tasks_bp.route("/api/tasks", methods=["GET", "POST"])
@login_required
def tasks_collection():
    user = current_user()
    if request.method == "GET":
        prefs = user.preferences.to_dict() if user.preferences else {}
        prioritized = get_prioritized_tasks(user.id, energy_level=prefs.get("energy_level", "medium"))
        completed = [t.to_dict() for t in Task.query.filter_by(user_id=user.id, status="Completed").order_by(Task.completed_at.desc()).all()]
        now = datetime.now()
        overdue = [
            t for t in prioritized
            if t.get("due_date") and datetime.fromisoformat(t["due_date"].replace("Z", "")) < now
        ]
        return jsonify({
            "pending": prioritized,
            "overdue": overdue,
            "completed": completed,
        })

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Task title is required."}), 400

    due_dt = None
    if data.get("due_date"):
        try:
            due_dt = datetime.fromisoformat(str(data["due_date"]).replace("Z", ""))
        except Exception:
            due_dt = None

    task = create_user_task(
        user_id=user.id,
        title=title,
        description=data.get("description", ""),
        category=data.get("category", "Personal"),
        priority=data.get("priority", "Medium"),
        due_date=due_dt,
        estimated_minutes=int(data.get("estimated_minutes") or 45),
        is_recurring=bool(data.get("is_recurring", False)),
        recurrence_rule=data.get("recurrence_rule", ""),
        subtasks=data.get("subtasks") or [],
    )
    return jsonify({"task": task.to_dict()}), 201


@tasks_bp.route("/api/tasks/<int:task_id>", methods=["PATCH", "DELETE"])
@login_required
def task_item(task_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    task = Task.query.filter_by(user_id=user.id, id=task_id).first()
    if not task:
        return jsonify({"error": "Task not found."}), 404

    if request.method == "DELETE":
        db.session.delete(task)
        db.session.commit()
        return jsonify({"success": True})

    data = request.get_json(silent=True) or {}
    if data.get("status") == "Completed":
        task = complete_user_task(user.id, task_id)
        return jsonify({"task": task.to_dict()})

    for field in ("title", "description", "category", "priority", "status", "estimated_minutes", "completion_pct"):
        if field in data and data[field] is not None:
            setattr(task, field, data[field])
    if "due_date" in data:
        if data["due_date"]:
            try:
                task.due_date = datetime.fromisoformat(str(data["due_date"]).replace("Z", ""))
            except Exception:
                pass
        else:
            task.due_date = None
    db.session.commit()
    return jsonify({"task": task.to_dict()})


@tasks_bp.route("/api/tasks/<int:task_id>/subtasks", methods=["POST"])
@login_required
def add_subtask(task_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    task = Task.query.filter_by(user_id=user.id, id=task_id).first()
    if not task:
        return jsonify({"error": "Task not found."}), 404
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Subtask title required."}), 400
    st = Subtask(task_id=task.id, title=title)
    db.session.add(st)
    db.session.commit()
    return jsonify({"subtask": st.to_dict()}), 201


@tasks_bp.route("/api/subtasks/<int:sub_id>/toggle", methods=["POST"])
@login_required
def toggle_subtask(sub_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    st = Subtask.query.join(Task).filter(Subtask.id == sub_id, Task.user_id == user.id).first()
    if not st:
        return jsonify({"error": "Subtask not found."}), 404
    st.is_completed = not st.is_completed
    task = st.task
    if task.subtasks:
        done = sum(1 for s in task.subtasks if s.is_completed)
        task.completion_pct = round((done / len(task.subtasks)) * 100)
    db.session.commit()
    return jsonify({"subtask": st.to_dict(), "completion_pct": task.completion_pct})
