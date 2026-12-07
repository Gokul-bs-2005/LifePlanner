import json
import re
from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional
import requests
from flask import current_app
from models import db
from models.user import User, UserPreferences
from models.planning import Task, DailySchedule, CalendarEvent
from models.chat import Message
from services.language_service import (
    detect_language,
    normalize_mixed_text,
    get_language_name,
    get_greeting,
)
from services.decision_engine import (
    analyze_human_situation,
    recommend_what_to_do_now,
    simulate_what_if,
    format_12h,
)
from services.memory_service import get_user_memories, extract_and_store_context_facts
from tools import agent_tools


def _build_system_prompt(user: User, prefs: dict, situation: dict, memories: list, target_lang: str) -> str:
    lang_name = get_language_name(target_lang)
    return (
        f"You are LifePilot AI, an intelligent personal life management agent for {user.full_name}.\n"
        f"Respond in {lang_name} ({target_lang}) unless the user asks to translate.\n"
        f"User Profile: Occupation={prefs.get('occupation')}, Modes={prefs.get('life_modes')}, "
        f"Wake={prefs.get('wake_time')}, Sleep={prefs.get('sleep_time')}, Energy={prefs.get('energy_level')}.\n"
        f"Current Situation Analysis: {json.dumps(situation, default=str)}\n"
        f"User Memories: {json.dumps(memories[:8], default=str)}\n"
        "You have internal Python tools: create_task, complete_task, create_daily_plan, create_weekly_plan, "
        "reschedule_task, prioritize_tasks, analyze_deadlines, create_reminder, track_habit, "
        "calculate_available_time, generate_progress_report, analyze_expenses, create_goal.\n"
        "If an action was executed by the tool engine, explain the result warmly, concisely, and clearly. "
        "Use Markdown tables for schedules. Never invent completed actions."
    )


def _call_configured_llm(messages_payload: List[Dict[str, str]]) -> Optional[str]:
    """Call the configured hosted provider or a local Ollama server."""
    provider = current_app.config.get("LLM_PROVIDER", "gemini").lower()
    api_key = current_app.config.get("LLM_API_KEY", "").strip()
    if provider != "ollama" and not api_key:
        return None

    default_models = {
        "ollama": "llama3.2",
        "gemini": "gemini-flash-lite-latest",
        "openai": "gpt-4o-mini",
    }
    default_model = default_models.get(provider, "gemini-flash-lite-latest")
    model = current_app.config.get("LLM_MODEL", default_model)
    base_url = current_app.config.get("LLM_BASE_URL", "").strip()
    timeout = int(current_app.config.get("LLM_TIMEOUT", 30))

    try:
        if provider == "ollama":
            url = (base_url.rstrip("/") if base_url else "http://localhost:11434") + "/api/chat"
            resp = requests.post(
                url,
                json={"model": model, "messages": messages_payload, "stream": False},
                timeout=timeout,
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"]
        elif provider == "gemini":
            url = (
                base_url
                or f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            )
            system_text = "\n".join(m["content"] for m in messages_payload if m["role"] == "system")
            contents = [
                {
                    "role": "model" if m["role"] == "assistant" else "user",
                    "parts": [{"text": m["content"]}],
                }
                for m in messages_payload
                if m["role"] != "system"
            ]
            resp = requests.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system_text}]},
                    "contents": contents,
                },
                timeout=timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]
        else:
            url = (base_url.rstrip("/") + "/chat/completions") if base_url else "https://api.openai.com/v1/chat/completions"
            resp = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages_payload, "temperature": 0.5},
                timeout=timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as exc:
        current_app.logger.warning(
            "Configured LLM request failed for provider %s (%s).",
            provider,
            type(exc).__name__,
        )
        return None


def _format_schedule_table(activities: List[Dict[str, Any]]) -> str:
    if not activities:
        return "_No activities scheduled yet._"
    lines = ["| Time | Activity | Priority | Status |", "|---|---|---|---|"]
    for a in activities:
        lines.append(
            f"| {format_12h(a['start_time'])} – {format_12h(a['end_time'])} | {a['title']} | {a['priority']} | {a['status']} |"
        )
    return "\n".join(lines)


def _execute_autonomous_tools(user_id: int, user_text: str, normalized_text: str, situation: dict) -> Dict[str, Any]:
    """
    Reasoning & Action Engine:
    Determines which Python tools to execute based on user intent & situation.
    """
    lower = normalized_text.lower()
    raw_lower = user_text.lower()
    executed_tools: List[str] = []
    cards: List[Dict[str, Any]] = []
    notes: List[str] = []

    if any(term in lower for term in ("bus", "buses", "ksrtc", "apsrtc")) and any(
        term in lower for term in ("ticket", "book", "booking", "reserve", "reservation", "search", "find")
    ):
        executed_tools.append("open_bus_booking_sites")
        cards.append({
            "type": "bus_booking_links",
            "data": {
                "providers": [
                    {"name": "Karnataka KSRTC", "url": "https://ksrtc.in/"},
                    {
                        "name": "APSRTC",
                        "url": "https://www.apsrtconline.in/oprs-web/avail/services.do",
                    },
                ],
            },
        })
        return {"tools": executed_tools, "cards": cards, "notes": notes}

    # 1. What-If simulation (read-only simulation, never mutates DB)
    if lower.startswith("what if") or "what if " in lower:
        today = date.today()
        sched = DailySchedule.query.filter_by(user_id=user_id, schedule_date=today).first()
        acts = [a.to_dict() for a in sched.activities] if sched else []
        tasks = [t.to_dict() for t in Task.query.filter_by(user_id=user_id).all()]
        sim = simulate_what_if(user_text, acts, tasks)
        executed_tools.append("simulate_what_if")
        cards.append({"type": "what_if", "data": sim})
        notes.append("**What-If Simulation (Preview Only — No Changes Saved):**\n" + "\n".join(f"- {n}" for n in sim["impact_summary"]))
        return {"tools": executed_tools, "cards": cards, "notes": notes}

    # 2. Reminder creation
    if any(k in lower for k in ("remind me", "reminder", "alert me")):
        title = re.sub(r"(?i)remind me( to)?|set a reminder( for)?", "", user_text).strip(" .") or "Scheduled Reminder"
        remind_dt = datetime.now() + timedelta(days=1)
        m_time = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", lower)
        if m_time:
            hr = int(m_time.group(1))
            mn = int(m_time.group(2) or 0)
            ampm = m_time.group(3)
            if ampm == "pm" and hr < 12:
                hr += 12
            if ampm == "am" and hr == 12:
                hr = 0
            base_day = date.today() + timedelta(days=1) if "tomorrow" in lower or "naale" in raw_lower or "kal" in raw_lower else date.today()
            remind_dt = datetime.combine(base_day, datetime.min.time()) + timedelta(hours=hr, minutes=mn)
        res = agent_tools.create_reminder(user_id, title[:140], remind_dt.isoformat(), user_text)
        executed_tools.append("create_reminder")
        cards.append({"type": "reminder", "data": res["reminder"]})
        notes.append(res["message"])

    # 3. Move / Reschedule activity or missed tasks
    if any(k in lower for k in ("move ", "reschedule", "postponed", "couldn't complete", "missed")):
        m_time = re.search(r"to\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)", lower)
        new_hhmm = None
        if m_time:
            hr = int(m_time.group(1))
            mn = int(m_time.group(2) or 0)
            if m_time.group(3) == "pm" and hr < 12:
                hr += 12
            if m_time.group(3) == "am" and hr == 12:
                hr = 0
            new_hhmm = f"{hr:02d}:{mn:02d}"
        target_kw = "exercise" if "exercise" in lower else ("assignment" if "assignment" in lower else "meeting")
        res = agent_tools.reschedule_task(user_id, target_kw, new_time=new_hhmm)
        executed_tools.append("reschedule_task")
        notes.append(res["message"])

    # 4. Task creation from natural language ("need to complete", "add task", "assignments", "college")
    if any(k in lower for k in ("add task", "create task", "need to complete", "complete madbeku", "assignment", "assignments")):
        if "remind me" not in lower:
            task_title = user_text.strip()[:120]
            if "assignment" in lower:
                task_title = "Complete Evening Assignments"
            prio = "High" if any(k in lower for k in ("urgent", "exam", "tomorrow", "today", "evening")) else "Medium"
            cat = "Study" if any(k in lower for k in ("college", "assignment", "exam", "study")) else "Personal"
            res = agent_tools.create_task(user_id, title=task_title, priority=prio, category=cat)
            executed_tools.append("create_task")
            cards.append({"type": "task", "data": res["task"]})
            notes.append(res["message"])

    # 5. Habit / Exercise / Goal creation
    if any(k in lower for k in ("start exercising", "new habit", "track habit")):
        res = agent_tools.track_habit(user_id, "Daily Exercise")
        executed_tools.append("track_habit")
        notes.append(res["message"])
    if "goal" in lower and any(k in lower for k in ("set ", "create ", "add ", "want to ")):
        res = agent_tools.create_goal(user_id, title=user_text.strip()[:120])
        executed_tools.append("create_goal")
        notes.append(res["message"])

    # 6. Finance / Expense analysis
    if any(k in lower for k in ("spent too much", "money", "expense", "budget", "finance", "food")):
        res = agent_tools.analyze_expenses(user_id)
        executed_tools.append("analyze_expenses")
        cards.append({"type": "finance", "data": {"total_expense": res["total_expense"], "net_savings": res["net_savings"], "alerts": res["alerts"]}})
        if res["alerts"] or res["suggestions"]:
            notes.extend(res["alerts"] + res["suggestions"])
        else:
            notes.append(f"This month's total expenses are {res['total_expense']:.2f} with net savings of {res['net_savings']:.2f}.")

    # 7. Daily / Weekly Plan generation or "What should I focus on today?"
    if any(k in lower for k in ("plan my day", "daily plan", "schedule", "timetable", "focus on today", "exhausted", "overwhelmed", "too much work", "only three hours", "free time", "exam")):
        mode = situation.get("recommended_mode", "Standard")
        plan_res = agent_tools.create_daily_plan(user_id, mode=mode)
        executed_tools.append("create_daily_plan")
        sched = plan_res["schedule"]
        cards.append({"type": "schedule", "data": sched})
        notes.append(f"Generated your **{mode}** daily timetable:\n\n{_format_schedule_table(sched['activities'])}")

    # 8. "What should I do now?"
    if "what should i do now" in lower or "next activity" in lower:
        today = date.today()
        sched = DailySchedule.query.filter_by(user_id=user_id, schedule_date=today).first()
        acts = [a.to_dict() for a in sched.activities] if sched else []
        tasks = [t.to_dict() for t in Task.query.filter_by(user_id=user_id).all()]
        prefs_obj = UserPreferences.query.filter_by(user_id=user_id).first()
        rec = recommend_what_to_do_now(tasks, acts, prefs_obj.to_dict() if prefs_obj else {})
        executed_tools.append("recommend_what_to_do_now")
        cards.append({"type": "recommendation", "data": rec})
        notes.append(f"**Recommended Now:** {rec['recommendation']}\n_{rec['reason']}_")

    return {"tools": executed_tools, "cards": cards, "notes": notes}


def process_user_message(user: User, conversation_id: int, user_text: str, explicit_lang: Optional[str] = None) -> Dict[str, Any]:
    """
    Full Autonomous AI Agent Loop:
    1. Perception: Detect language, normalize mixed input, analyze human situation.
    2. Learning: Extract and store new lifestyle facts in UserMemory.
    3. Reasoning & Action: Select and execute Python tools.
    4. Response Synthesis: Use configured LLM if available, or intelligent multilingual fallback.
    """
    prefs_obj = UserPreferences.query.filter_by(user_id=user.id).first()
    prefs = prefs_obj.to_dict() if prefs_obj else {}

    detected_lang, is_mixed = detect_language(user_text, default=prefs.get("preferred_language", "en"))
    target_lang = explicit_lang or detected_lang
    normalized = normalize_mixed_text(user_text) if is_mixed else user_text

    # Save user message
    user_msg = Message(
        conversation_id=conversation_id,
        role="user",
        content=user_text,
        language=target_lang,
    )
    db.session.add(user_msg)
    db.session.commit()

    # Load user context
    tasks = [t.to_dict() for t in Task.query.filter_by(user_id=user.id).all()]
    events = [e.to_dict() for e in CalendarEvent.query.filter_by(user_id=user.id).all()]
    memories = get_user_memories(user.id)

    # 1. Perception
    situation = analyze_human_situation(normalized, tasks, events, prefs)

    # 2. Learning & Adaptation
    learned = extract_and_store_context_facts(user.id, normalized)

    # 3. Reasoning & Action
    tool_outcome = _execute_autonomous_tools(user.id, user_text, normalized, situation)

    # 4. LLM Synthesis (with rule-based fallback)
    history = (
        Message.query.filter_by(conversation_id=conversation_id)
        .order_by(Message.created_at.desc())
        .limit(8)
        .all()
    )
    history.reverse()

    system_prompt = _build_system_prompt(user, prefs, situation, memories, target_lang)
    llm_messages = [{"role": "system", "content": system_prompt}]
    for m in history:
        llm_messages.append({"role": m.role, "content": m.content})
    if tool_outcome["notes"]:
        llm_messages.append({
            "role": "system",
            "content": "Executed internal tools with these verified results:\n" + "\n".join(tool_outcome["notes"]),
        })

    bus_search_requested = "open_bus_booking_sites" in tool_outcome["tools"]
    llm_reply = None if bus_search_requested else _call_configured_llm(llm_messages)

    if bus_search_requested:
        ai_source = "rule_based_engine"
        reply_text = (
            "I can't check live schedules, fares, or seat availability in LifePilot. "
            "Open an official booking page below, enter your route and travel date, and compare the options there. "
            "You'll confirm and pay on the operator's site."
        )
    elif llm_reply:
        reply_text = llm_reply
        ai_source = "llm"
    else:
        ai_source = "rule_based_engine"
        parts = []
        if tool_outcome["notes"]:
            if is_mixed and target_lang == "kn":
                parts.append("I understood your Kannada/English message! Here's how I've organized things for you:")
            elif is_mixed and target_lang == "hi":
                parts.append("I understood your Hindi/English message! Here's your updated plan:")
            else:
                parts.append(get_greeting(target_lang, user.full_name.split()[0], "day"))

            if situation["findings"]:
                parts.append("**Situation Analysis:**\n" + "\n".join(f"- {f}" for f in situation["findings"]))
            parts.extend(tool_outcome["notes"])
        else:
            provider = current_app.config.get("LLM_PROVIDER", "openai").lower()
            if provider == "ollama":
                parts.append(
                    "I couldn't connect to your local Ollama model. Make sure Ollama is running and "
                    "the model is installed (for example, run `ollama pull llama3.2`), then try again."
                )
            elif current_app.config.get("LLM_API_KEY", "").strip():
                parts.append(
                    "I couldn't reach the configured AI provider, so I couldn't answer that question. "
                    "Please check the server logs and your LLM provider settings, then try again."
                )
            else:
                parts.append(
                    f"{provider.title()} is selected, but no `LLM_API_KEY` is configured. "
                    "Add your provider's key to `.env` and restart the app to enable answers to general questions."
                )

        if learned:
            parts.append("_Memory updated: " + ", ".join(learned) + "._")

        reply_text = "\n\n".join(parts)

    meta = {
        "ai_source": ai_source,
        "detected_language": target_lang,
        "is_mixed_language": is_mixed,
        "tools_executed": tool_outcome["tools"],
        "cards": tool_outcome["cards"],
        "situation": situation,
    }
    assistant_msg = Message(
        conversation_id=conversation_id,
        role="assistant",
        content=reply_text,
        language=target_lang,
        metadata_json=json.dumps(meta, default=str),
    )
    db.session.add(assistant_msg)
    db.session.commit()

    return assistant_msg.to_dict()
