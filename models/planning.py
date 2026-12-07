from datetime import datetime, date, timezone
from models import db


def utcnow():
    return datetime.now(timezone.utc)


class Task(db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    category = db.Column(db.String(50), default="Personal")  # Work|Study|Personal|Health|Finance|Household
    priority = db.Column(db.String(20), default="Medium")  # Critical|High|Medium|Low
    status = db.Column(db.String(30), default="Pending")  # Pending|In Progress|Completed|Postponed|Skipped
    start_date = db.Column(db.Date, nullable=True)
    due_date = db.Column(db.DateTime, nullable=True)
    estimated_minutes = db.Column(db.Integer, default=45)
    completion_pct = db.Column(db.Integer, default=0)
    is_recurring = db.Column(db.Boolean, default=False)
    recurrence_rule = db.Column(db.String(50), default="")  # daily|weekly|monthly
    depends_on_task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=True)
    postpone_count = db.Column(db.Integer, default=0)
    is_flexible = db.Column(db.Boolean, default=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    subtasks = db.relationship("Subtask", backref="task", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "estimated_minutes": self.estimated_minutes,
            "completion_pct": self.completion_pct,
            "is_recurring": self.is_recurring,
            "recurrence_rule": self.recurrence_rule,
            "depends_on_task_id": self.depends_on_task_id,
            "postpone_count": self.postpone_count,
            "is_flexible": self.is_flexible,
            "subtasks": [s.to_dict() for s in self.subtasks],
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Subtask(db.Model):
    __tablename__ = "subtasks"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    is_completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "title": self.title,
            "is_completed": self.is_completed,
        }


class DailySchedule(db.Model):
    __tablename__ = "daily_schedules"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    schedule_date = db.Column(db.Date, default=date.today, nullable=False, index=True)
    summary = db.Column(db.Text, default="")
    mode = db.Column(db.String(50), default="Standard")  # Standard|Light|Emergency|ExamFocus
    is_approved = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    activities = db.relationship(
        "ScheduleActivity",
        backref="schedule",
        order_by="ScheduleActivity.start_time",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "schedule_date": self.schedule_date.isoformat(),
            "summary": self.summary,
            "mode": self.mode,
            "is_approved": self.is_approved,
            "activities": [a.to_dict() for a in self.activities],
        }


class ScheduleActivity(db.Model):
    __tablename__ = "schedule_activities"

    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(
        db.Integer, db.ForeignKey("daily_schedules.id"), nullable=False, index=True
    )
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), default="General")
    start_time = db.Column(db.String(10), nullable=False)  # HH:MM (24h)
    end_time = db.Column(db.String(10), nullable=False)  # HH:MM (24h)
    priority = db.Column(db.String(20), default="Medium")
    status = db.Column(db.String(30), default="Pending")  # Pending|Completed|Partial|Skipped|Postponed
    is_fixed = db.Column(db.Boolean, default=False)
    notes = db.Column(db.Text, default="")
    sort_order = db.Column(db.Integer, default=0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "schedule_id": self.schedule_id,
            "task_id": self.task_id,
            "title": self.title,
            "category": self.category,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "priority": self.priority,
            "status": self.status,
            "is_fixed": self.is_fixed,
            "notes": self.notes,
            "sort_order": self.sort_order,
        }


class CalendarEvent(db.Model):
    __tablename__ = "calendar_events"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    event_type = db.Column(db.String(40), default="Event")  # Event|Appointment|Meeting|Deadline|Personal
    start_datetime = db.Column(db.DateTime, nullable=False, index=True)
    end_datetime = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(200), default="")
    is_recurring = db.Column(db.Boolean, default=False)
    recurrence_rule = db.Column(db.String(50), default="")
    is_fixed = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "event_type": self.event_type,
            "start_datetime": self.start_datetime.isoformat(),
            "end_datetime": self.end_datetime.isoformat(),
            "location": self.location,
            "is_recurring": self.is_recurring,
            "recurrence_rule": self.recurrence_rule,
            "is_fixed": self.is_fixed,
        }


class Reminder(db.Model):
    __tablename__ = "reminders"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, default="")
    remind_at = db.Column(db.DateTime, nullable=False, index=True)
    is_triggered = db.Column(db.Boolean, default=False)
    is_completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "remind_at": self.remind_at.isoformat(),
            "is_triggered": self.is_triggered,
            "is_completed": self.is_completed,
        }
