from datetime import datetime, timezone
from models import db


def utcnow():
    return datetime.now(timezone.utc)


class Conversation(db.Model):
    __tablename__ = "conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), default="New Conversation", nullable=False)
    language = db.Column(db.String(20), default="en", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    messages = db.relationship(
        "Message", backref="conversation", order_by="Message.created_at", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "language": self.language,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "message_count": len(self.messages),
        }


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("conversations.id"), nullable=False, index=True
    )
    role = db.Column(db.String(20), nullable=False)  # user | assistant | system
    content = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(20), default="en")
    metadata_json = db.Column(db.Text, default="{}")  # tool calls, cards, situation summary
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        import json

        try:
            meta = json.loads(self.metadata_json or "{}")
        except Exception:
            meta = {}
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "role": self.role,
            "content": self.content,
            "language": self.language,
            "metadata": meta,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AgentAction(db.Model):
    __tablename__ = "agent_actions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("conversations.id"), nullable=True)
    tool_name = db.Column(db.String(100), nullable=False)
    arguments_json = db.Column(db.Text, default="{}")
    result_json = db.Column(db.Text, default="{}")
    status = db.Column(db.String(30), default="executed", nullable=False)  # executed|pending_confirmation|failed|cancelled
    requires_confirmation = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        import json

        return {
            "id": self.id,
            "tool_name": self.tool_name,
            "arguments": json.loads(self.arguments_json or "{}"),
            "result": json.loads(self.result_json or "{}"),
            "status": self.status,
            "requires_confirmation": self.requires_confirmation,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
