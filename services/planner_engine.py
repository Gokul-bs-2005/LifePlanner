from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional
from services.decision_engine import parse_hhmm, format_hhmm, score_task


def _overlaps(s1: int, e1: int, s2: int, e2: int) -> bool:
    return max(s1, s2) < min(e1, e2)


def _find_free_slot(
    occupied: List[tuple],
    duration: int,
    earliest: int,
    latest: int,
) -> Optional[tuple]:
    """Find earliest non-overlapping [start, start+duration] slot."""
    occupied_sorted = sorted(occupied, key=lambda x: x[0])
    cursor = earliest
    for occ_s, occ_e in occupied_sorted:
        if cursor + duration <= occ_s:
            return (cursor, cursor + duration)
        if occ_e > cursor:
            cursor = occ_e
    if cursor + duration <= latest:
        return (cursor, cursor + duration)
    return None


def generate_daily_plan_blocks(
    target_date: date,
    prefs: Dict[str, Any],
    tasks: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    habits: Optional[List[Dict[str, Any]]] = None,
    mode: str = "Standard",
) -> List[Dict[str, Any]]:
    """
    Generate a realistic, non-overlapping personalized daily timetable.
    Respects wake/sleep, meals, travel, fixed commitments, breaks, and mode (Standard/Light/Emergency/ExamFocus).
    """
    wake_m = parse_hhmm(prefs.get("wake_time", "06:30"))
    sleep_m = parse_hhmm(prefs.get("sleep_time", "22:30"))
    if sleep_m <= wake_m:
        sleep_m = 22 * 60 + 30
    work_s = parse_hhmm(prefs.get("work_start", "09:00"))
    work_e = parse_hhmm(prefs.get("work_end", "17:30"))
    travel_m = int(prefs.get("daily_travel_minutes") or 0)
    life_modes = prefs.get("life_modes") or ["Personal"]

    blocks: List[Dict[str, Any]] = []
    occupied: List[tuple] = []

    def add_block(title: str, s: int, e: int, category: str, priority: str, is_fixed: bool = False, task_id: Optional[int] = None, notes: str = ""):
        if e <= s:
            return
        blocks.append({
            "task_id": task_id,
            "title": title,
            "category": category,
            "start_time": format_hhmm(s),
            "end_time": format_hhmm(e),
            "priority": priority,
            "status": "Pending",
            "is_fixed": is_fixed,
            "notes": notes,
        })
        occupied.append((s, e))

    # 1. Wake up & Morning routine
    add_block("Wake up & Morning Refresh", wake_m, wake_m + 30, "Health", "High", is_fixed=True)

    # 2. Fixed calendar events for target_date
    for ev in events:
        try:
            ev_s = datetime.fromisoformat(str(ev["start_datetime"]).replace("Z", ""))
            ev_e = datetime.fromisoformat(str(ev["end_datetime"]).replace("Z", ""))
            if ev_s.date() == target_date:
                s_m = max(wake_m, ev_s.hour * 60 + ev_s.minute)
                e_m = min(sleep_m, ev_e.hour * 60 + ev_e.minute)
                if e_m > s_m:
                    add_block(
                        ev["title"],
                        s_m,
                        e_m,
                        ev.get("event_type", "Event"),
                        "High",
                        is_fixed=True,
                        notes=ev.get("location", ""),
                    )
        except Exception:
            continue

    # 3. Meals & Sleep protection
    breakfast_s = max(wake_m + 60, 8 * 60)
    if not any(_overlaps(breakfast_s, breakfast_s + 30, os, oe) for os, oe in occupied):
        add_block("Breakfast", breakfast_s, breakfast_s + 30, "Health", "Medium", is_fixed=True)

    lunch_s = 13 * 60
    if not any(_overlaps(lunch_s, lunch_s + 45, os, oe) for os, oe in occupied):
        add_block("Lunch & Rest", lunch_s, lunch_s + 45, "Health", "Medium", is_fixed=True)

    dinner_s = 20 * 60
    if dinner_s + 45 <= sleep_m and not any(_overlaps(dinner_s, dinner_s + 45, os, oe) for os, oe in occupied):
        add_block("Dinner", dinner_s, dinner_s + 45, "Health", "Medium", is_fixed=True)

    # Wind-down before sleep
    wind_s = max(wake_m + 120, sleep_m - 45)
    if not any(_overlaps(wind_s, sleep_m, os, oe) for os, oe in occupied):
        add_block("Relaxation & Sleep Prep", wind_s, sleep_m, "Health", "High", is_fixed=True)

    # 4. Commute / Travel if applicable
    if travel_m >= 15 and ("Student" in life_modes or "Employee" in life_modes):
        commute_s = max(wake_m + 30, work_s - travel_m)
        if not any(_overlaps(commute_s, commute_s + travel_m, os, oe) for os, oe in occupied):
            add_block("Commute / Travel", commute_s, commute_s + travel_m, "Personal", "Medium", is_fixed=True)

    # 5. Habits (skipped in Emergency mode unless high priority)
    if mode != "Emergency":
        for h in (habits or [])[:3]:
            h_dur = min(45, int(h.get("target_minutes") or 30))
            pref_m = parse_hhmm(h.get("preferred_time", "07:00"))
            slot = _find_free_slot(occupied, h_dur, max(wake_m + 30, pref_m), sleep_m - 60)
            if slot:
                add_block(f"Habit: {h['name']}", slot[0], slot[1], "Health", "Medium", is_fixed=False)

    # 6. Prioritized pending tasks
    pending = [t for t in tasks if t.get("status") not in ("Completed", "Skipped")]
    now_ref = datetime.combine(target_date, datetime.min.time()) + timedelta(hours=8)
    scored = [score_task(t, now=now_ref, energy_level=prefs.get("energy_level", "medium")) for t in pending]
    scored.sort(key=lambda x: x["score"], reverse=True)

    max_tasks = 3 if mode == "Light" else (4 if mode == "Emergency" else 6)
    placed_count = 0
    for item in scored:
        if placed_count >= max_tasks:
            break
        t_obj = next((t for t in pending if t["id"] == item["task_id"]), None)
        if not t_obj:
            continue
        if mode == "Emergency" and t_obj.get("priority") not in ("Critical", "High"):
            continue
        dur = max(15, min(120, int(t_obj.get("estimated_minutes") or 45)))
        slot = _find_free_slot(occupied, dur, wake_m + 30, sleep_m - 60)
        if slot:
            add_block(
                t_obj["title"],
                slot[0],
                slot[1],
                t_obj.get("category", "Personal"),
                t_obj.get("priority", "Medium"),
                is_fixed=not t_obj.get("is_flexible", True),
                task_id=t_obj["id"],
                notes=item["reason"],
            )
            placed_count += 1
            # Insert a 10-minute break after deep blocks
            if dur >= 45 and mode != "Emergency":
                brk = _find_free_slot(occupied, 10, slot[1], sleep_m - 45)
                if brk and brk[0] == slot[1]:
                    add_block("Short Break", brk[0], brk[1], "Health", "Low", is_fixed=False)

    blocks.sort(key=lambda b: parse_hhmm(b["start_time"]))
    for idx, b in enumerate(blocks):
        b["sort_order"] = idx
    return blocks


def reschedule_missed_task(
    task: Dict[str, Any],
    current_blocks: List[Dict[str, Any]],
    sleep_time: str = "22:30",
    current_hhmm: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Analyze remaining schedule after a missed activity and place it into an open slot
    or reorganize flexible low-priority blocks without blindly pushing everything to tomorrow.
    """
    now_m = parse_hhmm(current_hhmm) if current_hhmm else (datetime.now().hour * 60 + datetime.now().minute)
    sleep_m = parse_hhmm(sleep_time)
    dur = max(15, min(120, int(task.get("estimated_minutes") or 45)))

    occupied = []
    flexible_low = []
    for b in current_blocks:
        s = parse_hhmm(b["start_time"])
        e = parse_hhmm(b["end_time"])
        if b.get("status") in ("Completed", "Pending", "Partial") and e > now_m:
            occupied.append((max(s, now_m), e))
            if not b.get("is_fixed") and b.get("priority") in ("Low", "Medium") and b.get("status") == "Pending":
                flexible_low.append(b)

    slot = _find_free_slot(occupied, dur, now_m, sleep_m - 45)
    if slot:
        return {
            "fitted_today": True,
            "new_start": format_hhmm(slot[0]),
            "new_end": format_hhmm(slot[1]),
            "displaced_activity": None,
            "message": f"Scheduled '{task['title']}' today from {format_hhmm(slot[0])} to {format_hhmm(slot[1])}.",
        }

    # Try displacing one flexible low-priority activity
    for flex in flexible_low:
        fs = parse_hhmm(flex["start_time"])
        fe = parse_hhmm(flex["end_time"])
        if fe - fs >= dur:
            return {
                "fitted_today": True,
                "new_start": flex["start_time"],
                "new_end": format_hhmm(fs + dur),
                "displaced_activity": flex["title"],
                "message": (
                    f"Reorganized flexible task '{flex['title']}' to make room for '{task['title']}' "
                    f"at {flex['start_time']}–{format_hhmm(fs + dur)}."
                ),
            }

    return {
        "fitted_today": False,
        "new_start": "09:00",
        "new_end": format_hhmm(9 * 60 + dur),
        "displaced_activity": None,
        "message": f"Today is at full capacity; prioritized '{task['title']}' for tomorrow morning at 09:00.",
    }
