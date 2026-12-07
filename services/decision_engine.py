from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional


PRIORITY_WEIGHTS = {
    "Critical": 100,
    "High": 75,
    "Medium": 45,
    "Low": 20,
}


def parse_hhmm(hhmm: str) -> int:
    """Convert HH:MM string to minutes since midnight."""
    try:
        parts = hhmm.strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return 0


def format_hhmm(minutes: int) -> str:
    """Convert minutes since midnight to HH:MM (24h)."""
    minutes = max(0, min(23 * 60 + 59, minutes))
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def format_12h(hhmm: str) -> str:
    """Convert HH:MM to readable 12-hour format like 6:30 AM."""
    mins = parse_hhmm(hhmm)
    hour24 = mins // 60
    minute = mins % 60
    ampm = "AM" if hour24 < 12 else "PM"
    hour12 = hour24 % 12 or 12
    return f"{hour12}:{minute:02d} {ampm}"


def calculate_available_minutes(
    wake_time: str = "06:30",
    sleep_time: str = "22:30",
    fixed_events: Optional[List[Dict[str, Any]]] = None,
    travel_minutes: int = 30,
) -> Dict[str, Any]:
    """Calculate total waking minutes, committed minutes, and free minutes."""
    wake_m = parse_hhmm(wake_time)
    sleep_m = parse_hhmm(sleep_time)
    if sleep_m <= wake_m:
        sleep_m = 22 * 60 + 30
    total_waking = sleep_m - wake_m
    meal_break_reserve = 90  # breakfast + lunch + dinner/breaks

    committed = 0
    for ev in fixed_events or []:
        s = ev.get("start_minutes", 0)
        e = ev.get("end_minutes", 0)
        if e > s:
            committed += e - s

    free_minutes = max(0, total_waking - committed - meal_break_reserve - travel_minutes)
    return {
        "total_waking_minutes": total_waking,
        "committed_minutes": committed,
        "meal_break_reserve": meal_break_reserve,
        "travel_minutes": travel_minutes,
        "free_minutes": free_minutes,
        "free_hours": round(free_minutes / 60.0, 2),
    }


def score_task(task: Dict[str, Any], now: Optional[datetime] = None, energy_level: str = "medium") -> Dict[str, Any]:
    """
    Reasoning engine: compute priority score and human-readable explanation
    based on deadline urgency, importance, duration, dependencies, and energy.
    """
    now = now or datetime.now()
    base = PRIORITY_WEIGHTS.get(task.get("priority", "Medium"), 45)
    reasons = [f"Priority is {task.get('priority', 'Medium')}"]

    due_raw = task.get("due_date")
    urgency_bonus = 0
    if due_raw:
        try:
            due_dt = datetime.fromisoformat(str(due_raw).replace("Z", ""))
            hours_left = (due_dt - now).total_seconds() / 3600.0
            if hours_left < 0:
                urgency_bonus = 90
                reasons.append("Overdue — needs immediate attention")
            elif hours_left <= 24:
                urgency_bonus = 70
                reasons.append("Due within 24 hours")
            elif hours_left <= 72:
                urgency_bonus = 40
                reasons.append("Due within 3 days")
            elif hours_left <= 168:
                urgency_bonus = 15
                reasons.append("Due this week")
        except Exception:
            pass

    postpone_count = int(task.get("postpone_count") or 0)
    postpone_bonus = min(30, postpone_count * 10)
    if postpone_count >= 2:
        reasons.append(f"Postponed {postpone_count} times")

    est = int(task.get("estimated_minutes") or 45)
    energy_adj = 0
    if energy_level == "low" and est <= 30:
        energy_adj = 15
        reasons.append("Short duration fits low energy")
    elif energy_level == "high" and est >= 60:
        energy_adj = 10
        reasons.append("Deep-work block fits high energy")

    dep_penalty = -35 if task.get("depends_on_incomplete") else 0
    if dep_penalty < 0:
        reasons.append("Blocked by an incomplete dependency")

    total_score = base + urgency_bonus + postpone_bonus + energy_adj + dep_penalty
    return {
        "task_id": task.get("id"),
        "title": task.get("title"),
        "score": total_score,
        "reason": "; ".join(reasons),
    }


def analyze_human_situation(
    user_message: str,
    tasks: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    prefs: Dict[str, Any],
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Perception & Situation Understanding Engine:
    Identifies overload, insufficient time, conflicts, approaching deadlines,
    repeatedly postponed tasks, exhaustion/overwhelm, and unrealistic goals.
    """
    now = now or datetime.now()
    lower = (user_message or "").lower()

    signals = {
        "is_overwhelmed": any(k in lower for k in ("overwhelmed", "too much", "stressed", "burnout", "pressure")),
        "is_exhausted": any(k in lower for k in ("exhausted", "tired", "sleepy", "drained", "sick", "fatigue")),
        "has_exam_urgency": any(k in lower for k in ("exam", "test", "viva", "interview", "deadline tomorrow")),
        "missed_tasks": any(k in lower for k in ("couldn't complete", "missed", "unfinished", "postponed", "delayed")),
        "limited_time": any(k in lower for k in ("only", "free time", "hours left", "busy day")),
    }

    pending = [t for t in tasks if t.get("status") not in ("Completed", "Skipped")]
    total_pending_mins = sum(int(t.get("estimated_minutes") or 45) for t in pending)

    fixed_blocks = []
    for ev in events:
        try:
            s = datetime.fromisoformat(str(ev["start_datetime"]).replace("Z", ""))
            e = datetime.fromisoformat(str(ev["end_datetime"]).replace("Z", ""))
            if s.date() == now.date():
                fixed_blocks.append({
                    "title": ev.get("title"),
                    "start_minutes": s.hour * 60 + s.minute,
                    "end_minutes": e.hour * 60 + e.minute,
                })
        except Exception:
            continue

    avail = calculate_available_minutes(
        wake_time=prefs.get("wake_time", "06:30"),
        sleep_time=prefs.get("sleep_time", "22:30"),
        fixed_events=fixed_blocks,
        travel_minutes=int(prefs.get("daily_travel_minutes", 30)),
    )

    at_risk_deadlines = []
    repeatedly_postponed = []
    for t in pending:
        if int(t.get("postpone_count") or 0) >= 2:
            repeatedly_postponed.append(t.get("title"))
        if t.get("due_date"):
            try:
                due_dt = datetime.fromisoformat(str(t["due_date"]).replace("Z", ""))
                hours_left = (due_dt - now).total_seconds() / 3600.0
                if hours_left <= 48:
                    at_risk_deadlines.append({
                        "id": t.get("id"),
                        "title": t.get("title"),
                        "hours_left": round(hours_left, 1),
                        "estimated_minutes": t.get("estimated_minutes", 45),
                    })
            except Exception:
                pass

    # Detect overlapping calendar events today
    sorted_blocks = sorted(fixed_blocks, key=lambda x: x["start_minutes"])
    conflicts = []
    for i in range(len(sorted_blocks) - 1):
        if sorted_blocks[i]["end_minutes"] > sorted_blocks[i + 1]["start_minutes"]:
            conflicts.append(
                f"{sorted_blocks[i]['title']} overlaps with {sorted_blocks[i + 1]['title']}"
            )

    overload_ratio = (
        round(total_pending_mins / avail["free_minutes"], 2)
        if avail["free_minutes"] > 0
        else (9.9 if total_pending_mins > 0 else 0.0)
    )

    findings = []
    if overload_ratio > 1.2 or signals["is_overwhelmed"]:
        findings.append(
            f"Workload exceeds today's free capacity ({total_pending_mins} min pending vs {avail['free_minutes']} min free)."
        )
    if signals["is_exhausted"]:
        findings.append("Low energy detected — recommending a lighter schedule with recovery breaks.")
    if at_risk_deadlines:
        findings.append(f"{len(at_risk_deadlines)} task(s) have deadlines within 48 hours.")
    if repeatedly_postponed:
        findings.append(f"Repeatedly postponed: {', '.join(repeatedly_postponed[:3])}.")
    if conflicts:
        findings.append(f"Schedule conflicts detected: {'; '.join(conflicts)}.")

    recommended_mode = "Standard"
    if prefs.get("emergency_mode"):
        recommended_mode = "Emergency"
    elif signals["is_exhausted"]:
        recommended_mode = "Light"
    elif signals["has_exam_urgency"]:
        recommended_mode = "ExamFocus"

    return {
        "signals": signals,
        "pending_count": len(pending),
        "total_pending_minutes": total_pending_mins,
        "available_time": avail,
        "overload_ratio": overload_ratio,
        "at_risk_deadlines": at_risk_deadlines,
        "repeatedly_postponed": repeatedly_postponed,
        "conflicts": conflicts,
        "findings": findings,
        "recommended_mode": recommended_mode,
    }


def recommend_what_to_do_now(
    tasks: List[Dict[str, Any]],
    schedule_activities: List[Dict[str, Any]],
    prefs: Dict[str, Any],
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """'What Should I Do Now?' decision logic."""
    now = now or datetime.now()
    now_mins = now.hour * 60 + now.minute

    # Check if a scheduled activity is active right now
    for act in schedule_activities:
        if act.get("status") in ("Pending", "Partial"):
            s = parse_hhmm(act["start_time"])
            e = parse_hhmm(act["end_time"])
            if s <= now_mins <= e:
                return {
                    "recommendation": act["title"],
                    "type": "scheduled_activity",
                    "time_window": f"{format_12h(act['start_time'])} – {format_12h(act['end_time'])}",
                    "reason": f"This is currently scheduled on your timetable ({act.get('priority', 'Medium')} priority).",
                }

    # Find minutes until next fixed activity
    next_fixed_mins = None
    next_title = None
    for act in sorted(schedule_activities, key=lambda a: parse_hhmm(a["start_time"])):
        s = parse_hhmm(act["start_time"])
        if s > now_mins and act.get("status") == "Pending":
            next_fixed_mins = s - now_mins
            next_title = act["title"]
            break

    pending = [t for t in tasks if t.get("status") not in ("Completed", "Skipped")]
    if not pending:
        return {
            "recommendation": "Take a short mindful break or review tomorrow's goals",
            "type": "rest",
            "time_window": f"{next_fixed_mins} min free" if next_fixed_mins else "Open",
            "reason": "All pending tasks are clear right now.",
        }

    scored = [score_task(t, now=now, energy_level=prefs.get("energy_level", "medium")) for t in pending]
    scored.sort(key=lambda x: x["score"], reverse=True)

    # Prefer a task that fits the window before next scheduled event if window is tight
    chosen = scored[0]
    if next_fixed_mins and next_fixed_mins < 45:
        for cand in scored:
            t_obj = next((t for t in pending if t["id"] == cand["task_id"]), None)
            if t_obj and int(t_obj.get("estimated_minutes") or 45) <= next_fixed_mins:
                chosen = cand
                break

    window_note = (
        f"You have {next_fixed_mins} minutes free before '{next_title}'."
        if next_fixed_mins
        else "You have open time right now."
    )
    return {
        "recommendation": chosen["title"],
        "task_id": chosen["task_id"],
        "type": "prioritized_task",
        "time_window": window_note,
        "reason": f"{window_note} Recommended because: {chosen['reason']}.",
    }


def simulate_what_if(
    scenario_text: str,
    schedule_activities: List[Dict[str, Any]],
    tasks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """'What If?' Planner simulator: computes impact without saving to DB."""
    lower = (scenario_text or "").lower()
    shift_minutes = 0
    added_meeting_minutes = 0
    skip_study = False

    if "late" in lower or "oversleep" in lower:
        shift_minutes = 120 if ("two" in lower or "2" in lower) else 60
    if "meeting" in lower or "call" in lower:
        added_meeting_minutes = 60
    if "cannot study" in lower or "skip study" in lower or "no study" in lower:
        skip_study = True

    simulated = []
    impact_notes = []

    for act in schedule_activities:
        item = dict(act)
        if skip_study and item.get("category") in ("Study", "Learning"):
            item["status"] = "Postponed (Simulated)"
            impact_notes.append(f"Moved '{item['title']}' to tomorrow's high-priority queue.")
        elif shift_minutes > 0 and not item.get("is_fixed") and item.get("status") == "Pending":
            new_s = parse_hhmm(item["start_time"]) + shift_minutes
            new_e = parse_hhmm(item["end_time"]) + shift_minutes
            if new_e <= 22 * 60 + 30:
                item["start_time"] = format_hhmm(new_s)
                item["end_time"] = format_hhmm(new_e)
            else:
                item["status"] = "Deferred (Simulated)"
                impact_notes.append(f"'{item['title']}' no longer fits before sleep and would be deferred.")
        simulated.append(item)

    if added_meeting_minutes > 0:
        impact_notes.append(
            f"Adding a {added_meeting_minutes}-minute meeting reduces flexible task capacity; low-priority tasks would be shifted."
        )

    if not impact_notes:
        impact_notes.append("Your core fixed commitments remain protected; flexible tasks can shift by 30–60 minutes.")

    return {
        "scenario": scenario_text,
        "simulated_activities": simulated,
        "impact_summary": impact_notes,
        "requires_approval": True,
    }
