from datetime import datetime, date, timezone
from models import db


def utcnow():
    return datetime.now(timezone.utc)


class Goal(db.Model):
    __tablename__ = "goals"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    horizon = db.Column(db.String(30), default="Monthly")  # Daily|Weekly|Monthly|Long-Term
    category = db.Column(db.String(50), default="Personal")
    milestones_json = db.Column(db.Text, default="[]")  # JSON list of {title, done}
    progress_pct = db.Column(db.Integer, default=0)
    target_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(30), default="Active")  # Active|Completed|Paused
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        import json

        try:
            milestones = json.loads(self.milestones_json or "[]")
        except Exception:
            milestones = []
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "horizon": self.horizon,
            "category": self.category,
            "milestones": milestones,
            "progress_pct": self.progress_pct,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "status": self.status,
        }


class Habit(db.Model):
    __tablename__ = "habits"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    frequency = db.Column(db.String(30), default="daily")  # daily|weekdays|weekly
    preferred_time = db.Column(db.String(10), default="07:00")
    target_minutes = db.Column(db.Integer, default=30)
    current_streak = db.Column(db.Integer, default=0)
    best_streak = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    records = db.relationship("HabitRecord", backref="habit", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        today_str = date.today().isoformat()
        completed_today = any(
            r.record_date.isoformat() == today_str and r.completed for r in self.records
        )
        return {
            "id": self.id,
            "name": self.name,
            "frequency": self.frequency,
            "preferred_time": self.preferred_time,
            "target_minutes": self.target_minutes,
            "current_streak": self.current_streak,
            "best_streak": self.best_streak,
            "completed_today": completed_today,
            "total_completions": sum(1 for r in self.records if r.completed),
        }


class HabitRecord(db.Model):
    __tablename__ = "habit_records"

    id = db.Column(db.Integer, primary_key=True)
    habit_id = db.Column(db.Integer, db.ForeignKey("habits.id"), nullable=False, index=True)
    record_date = db.Column(db.Date, default=date.today, nullable=False)
    completed = db.Column(db.Boolean, default=True)
    notes = db.Column(db.String(200), default="")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "habit_id": self.habit_id,
            "record_date": self.record_date.isoformat(),
            "completed": self.completed,
            "notes": self.notes,
        }


class Income(db.Model):
    __tablename__ = "income"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    source = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    income_date = db.Column(db.Date, default=date.today, nullable=False)
    notes = db.Column(db.String(200), default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source,
            "amount": self.amount,
            "income_date": self.income_date.isoformat(),
            "notes": self.notes,
        }


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(50), default="General")  # Food|Transport|Bills|Education|Health|Shopping|Entertainment|General
    amount = db.Column(db.Float, nullable=False)
    expense_date = db.Column(db.Date, default=date.today, nullable=False)
    notes = db.Column(db.String(200), default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "amount": self.amount,
            "expense_date": self.expense_date.isoformat(),
            "notes": self.notes,
        }


class Budget(db.Model):
    __tablename__ = "budgets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False)
    monthly_limit = db.Column(db.Float, nullable=False)
    savings_target = db.Column(db.Float, default=0.0)
    month_year = db.Column(db.String(7), nullable=False)  # YYYY-MM

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "monthly_limit": self.monthly_limit,
            "savings_target": self.savings_target,
            "month_year": self.month_year,
        }
