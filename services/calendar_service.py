from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from models import db
from models.planning import CalendarEvent, Reminder


def detect_event_conflicts(
    user_id: int,
    start_dt: datetime,
    end_dt: datetime,
    exclude_event_id: Optional[int] = None,
) -> List[CalendarEvent]:
    """Return any existing events for the user that overlap [start_dt, end_dt)."""
    query = CalendarEvent.query.filter(
        CalendarEvent.user_id == user_id,
        CalendarEvent.start_datetime < end_dt,
        CalendarEvent.end_datetime > start_dt,
    )
    if exclude_event_id is not None:
        query = query.filter(CalendarEvent.id != exclude_event_id)
    return query.order_by(CalendarEvent.start_datetime).all()


def suggest_alternative_slots(
    user_id: int,
    target_date: datetime,
    duration_minutes: int = 60,
    count: int = 3,
) -> List[Dict[str, str]]:
    """Suggest non-conflicting alternative time slots on target_date."""
    day_start = target_date.replace(hour=7, minute=0, second=0, microsecond=0)
    day_end = target_date.replace(hour=21, minute=30, second=0, microsecond=0)
    events = (
        CalendarEvent.query.filter(
            CalendarEvent.user_id == user_id,
            CalendarEvent.start_datetime >= day_start,
            CalendarEvent.start_datetime <= day_end,
        )
        .order_by(CalendarEvent.start_datetime)
        .all()
    )
    slots = []
    cursor = day_start
    delta = timedelta(minutes=duration_minutes)
    for ev in events:
        if cursor + delta <= ev.start_datetime:
            slots.append({
                "start": cursor.isoformat(),
                "end": (cursor + delta).isoformat(),
                "label": f"{cursor.strftime('%I:%M %p')} – {(cursor + delta).strftime('%I:%M %p')}",
            })
            if len(slots) >= count:
                return slots
        if ev.end_datetime > cursor:
            cursor = ev.end_datetime
    while cursor + delta <= day_end and len(slots) < count:
        slots.append({
            "start": cursor.isoformat(),
            "end": (cursor + delta).isoformat(),
            "label": f"{cursor.strftime('%I:%M %p')} – {(cursor + delta).strftime('%I:%M %p')}",
        })
        cursor += delta
    return slots


def create_calendar_event(
    user_id: int,
    title: str,
    start_dt: datetime,
    end_dt: datetime,
    event_type: str = "Event",
    description: str = "",
    location: str = "",
    is_recurring: bool = False,
    recurrence_rule: str = "",
) -> Dict[str, Any]:
    conflicts = detect_event_conflicts(user_id, start_dt, end_dt)
    ev = CalendarEvent(
        user_id=user_id,
        title=title.strip(),
        description=description.strip(),
        event_type=event_type,
        start_datetime=start_dt,
        end_datetime=end_dt,
        location=location.strip(),
        is_recurring=is_recurring,
        recurrence_rule=recurrence_rule,
    )
    db.session.add(ev)
    db.session.commit()
    result: Dict[str, Any] = {"event": ev.to_dict(), "has_conflict": bool(conflicts)}
    if conflicts:
        dur = max(15, int((end_dt - start_dt).total_seconds() // 60))
        result["conflicts"] = [c.to_dict() for c in conflicts]
        result["suggested_alternatives"] = suggest_alternative_slots(user_id, start_dt, dur)
    return result


def create_user_reminder(
    user_id: int, title: str, remind_at: datetime, message: str = ""
) -> Reminder:
    rem = Reminder(
        user_id=user_id,
        title=title.strip(),
        message=message.strip(),
        remind_at=remind_at,
    )
    db.session.add(rem)
    db.session.commit()
    return rem
