from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from models import db


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    reset_token = db.Column(db.String(128), nullable=True)
    reset_token_expiry = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    preferences = db.relationship(
        "UserPreferences", backref="user", uselist=False, cascade="all, delete-orphan"
    )
    memories = db.relationship("UserMemory", backref="user", cascade="all, delete-orphan")
    conversations = db.relationship("Conversation", backref="user", cascade="all, delete-orphan")
    tasks = db.relationship("Task", backref="user", cascade="all, delete-orphan")
    schedules = db.relationship("DailySchedule", backref="user", cascade="all, delete-orphan")
    events = db.relationship("CalendarEvent", backref="user", cascade="all, delete-orphan")
    reminders = db.relationship("Reminder", backref="user", cascade="all, delete-orphan")
    goals = db.relationship("Goal", backref="user", cascade="all, delete-orphan")
    habits = db.relationship("Habit", backref="user", cascade="all, delete-orphan")
    incomes = db.relationship("Income", backref="user", cascade="all, delete-orphan")
    expenses = db.relationship("Expense", backref="user", cascade="all, delete-orphan")
    budgets = db.relationship("Budget", backref="user", cascade="all, delete-orphan")
    documents = db.relationship("UploadedDocument", backref="user", cascade="all, delete-orphan")
    agent_actions = db.relationship("AgentAction", backref="user", cascade="all, delete-orphan")
    notifications = db.relationship("Notification", backref="user", cascade="all, delete-orphan")
    weekly_reports = db.relationship("WeeklyReport", backref="user", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UserPreferences(db.Model):
    __tablename__ = "user_preferences"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    preferred_language = db.Column(db.String(20), default="en", nullable=False)
    timezone = db.Column(db.String(64), default="Asia/Kolkata", nullable=False)
    theme = db.Column(db.String(20), default="dark", nullable=False)
    occupation = db.Column(db.String(100), default="General")
    age_group = db.Column(db.String(30), default="")
    life_modes = db.Column(db.Text, default='["Personal"]')  # JSON list of active modes
    wake_time = db.Column(db.String(10), default="06:30")
    sleep_time = db.Column(db.String(10), default="22:30")
    work_start = db.Column(db.String(10), default="09:00")
    work_end = db.Column(db.String(10), default="17:30")
    daily_travel_minutes = db.Column(db.Integer, default=30)
    preferred_work_style = db.Column(db.String(50), default="balanced")  # morning|afternoon|evening|balanced
    energy_level = db.Column(db.String(20), default="medium")  # low|medium|high
    emergency_mode = db.Column(db.Boolean, default=False)
    voice_enabled = db.Column(db.Boolean, default=True)
    auto_speak = db.Column(db.Boolean, default=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    def to_dict(self) -> dict:
        import json

        try:
            modes = json.loads(self.life_modes or '["Personal"]')
        except Exception:
            modes = ["Personal"]
        return {
            "preferred_language": self.preferred_language,
            "timezone": self.timezone,
            "theme": self.theme,
            "occupation": self.occupation,
            "age_group": self.age_group,
            "life_modes": modes,
            "wake_time": self.wake_time,
            "sleep_time": self.sleep_time,
            "work_start": self.work_start,
            "work_end": self.work_end,
            "daily_travel_minutes": self.daily_travel_minutes,
            "preferred_work_style": self.preferred_work_style,
            "energy_level": self.energy_level,
            "emergency_mode": self.emergency_mode,
            "voice_enabled": self.voice_enabled,
            "auto_speak": self.auto_speak,
        }


class UserMemory(db.Model):
    __tablename__ = "user_memory"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category = db.Column(db.String(50), default="general", nullable=False)
    key = db.Column(db.String(120), nullable=False)
    value = db.Column(db.Text, nullable=False)
    confidence = db.Column(db.Float, default=1.0)
    user_approved = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "key": self.key,
            "value": self.value,
            "confidence": self.confidence,
            "user_approved": self.user_approved,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
