import re
from typing import List, Dict, Any
from models import db
from models.user import UserMemory


def get_user_memories(user_id: int) -> List[Dict[str, Any]]:
    rows = UserMemory.query.filter_by(user_id=user_id).order_by(UserMemory.updated_at.desc()).all()
    return [m.to_dict() for m in rows]


def save_memory(
    user_id: int, key: str, value: str, category: str = "general", user_approved: bool = True
) -> UserMemory:
    existing = UserMemory.query.filter_by(user_id=user_id, key=key).first()
    if existing:
        existing.value = value
        existing.category = category
        existing.user_approved = user_approved
        db.session.commit()
        return existing
    mem = UserMemory(
        user_id=user_id,
        category=category,
        key=key,
        value=value,
        user_approved=user_approved,
    )
    db.session.add(mem)
    db.session.commit()
    return mem


def extract_and_store_context_facts(user_id: int, text: str) -> List[str]:
    """
    Learning & Adaptation: extract enduring lifestyle facts from natural conversation
    (e.g., wake time, occupation, exam dates, preferred study hours) and save to UserMemory.
    """
    saved_notes: List[str] = []
    lower = (text or "").lower()

    if any(w in lower for w in ("college", "university", "semester", "exam", "assignments")):
        save_memory(user_id, "life_role_hint", "Student / Academic commitments", category="occupation")
        saved_notes.append("Noted academic/student context")

    if any(w in lower for w in ("office", "client", "sprint", "standup", "boss")):
        save_memory(user_id, "work_context", "Working professional / client commitments", category="occupation")
        saved_notes.append("Noted work commitments")

    m_wake = re.search(r"wake up at (\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", lower)
    if m_wake:
        save_memory(user_id, "preferred_wake_time", m_wake.group(1), category="schedule")
        saved_notes.append(f"Saved wake time preference ({m_wake.group(1)})")

    if "prefer morning" in lower or "morning person" in lower:
        save_memory(user_id, "peak_focus_window", "Morning", category="preferences")
        saved_notes.append("Saved morning focus preference")
    elif "prefer evening" in lower or "night owl" in lower:
        save_memory(user_id, "peak_focus_window", "Evening / Night", category="preferences")
        saved_notes.append("Saved evening focus preference")

    return saved_notes
