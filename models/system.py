from datetime import datetime, timezone
from models import db


def utcnow():
    return datetime.now(timezone.utc)


class UploadedDocument(db.Model):
    __tablename__ = "uploaded_documents"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)
    file_size_bytes = db.Column(db.Integer, default=0)
    extracted_summary = db.Column(db.Text, default="")
    extracted_tasks_json = db.Column(db.Text, default="[]")
    extracted_dates_json = db.Column(db.Text, default="[]")
    confirmed_to_calendar = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        import json

        return {
            "id": self.id,
            "original_filename": self.original_filename,
            "file_type": self.file_type,
            "file_size_bytes": self.file_size_bytes,
            "extracted_summary": self.extracted_summary,
            "extracted_tasks": json.loads(self.extracted_tasks_json or "[]"),
            "extracted_dates": json.loads(self.extracted_dates_json or "[]"),
            "confirmed_to_calendar": self.confirmed_to_calendar,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notif_type = db.Column(db.String(30), default="info")  # info|reminder|warning|suggestion
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "notif_type": self.notif_type,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class WeeklyReport(db.Model):
    __tablename__ = "weekly_reports"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    week_start = db.Column(db.Date, nullable=False)
    week_end = db.Column(db.Date, nullable=False)
    completed_count = db.Column(db.Integer, default=0)
    missed_count = db.Column(db.Integer, default=0)
    productivity_score = db.Column(db.Float, default=0.0)
    report_json = db.Column(db.Text, default="{}")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        import json

        return {
            "id": self.id,
            "week_start": self.week_start.isoformat(),
            "week_end": self.week_end.isoformat(),
            "completed_count": self.completed_count,
            "missed_count": self.missed_count,
            "productivity_score": self.productivity_score,
            "report": json.loads(self.report_json or "{}"),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
