import json
import time
from datetime import date
from flask import Blueprint, request, jsonify, Response, stream_with_context
from models import db
from models.chat import Conversation, Message, AgentAction
from models.planning import Task, DailySchedule
from routes import current_user, login_required, validate_csrf
from services.ai_agent import process_user_message
from services.decision_engine import recommend_what_to_do_now, simulate_what_if
from services.voice_service import get_voice_config, prepare_text_for_speech
from tools import agent_tools

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/api/conversations", methods=["GET", "POST"])
@login_required
def conversations():
    user = current_user()
    if request.method == "GET":
        convs = Conversation.query.filter_by(user_id=user.id).order_by(Conversation.updated_at.desc()).all()
        return jsonify({"conversations": [c.to_dict() for c in convs]})

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "New Conversation").strip()[:200]
    lang = data.get("language") or (user.preferences.preferred_language if user.preferences else "en")
    conv = Conversation(user_id=user.id, title=title, language=lang)
    db.session.add(conv)
    db.session.commit()
    return jsonify({"conversation": conv.to_dict()}), 201


@chat_bp.route("/api/conversations/<int:conv_id>", methods=["GET", "PATCH", "DELETE"])
@login_required
def conversation_detail(conv_id: int):
    user = current_user()
    conv = Conversation.query.filter_by(user_id=user.id, id=conv_id).first()
    if not conv:
        return jsonify({"error": "Conversation not found."}), 404

    if request.method == "GET":
        return jsonify({
            "conversation": conv.to_dict(),
            "messages": [m.to_dict() for m in conv.messages],
        })

    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403

    if request.method == "PATCH":
        data = request.get_json(silent=True) or {}
        if data.get("title"):
            conv.title = str(data["title"]).strip()[:200]
            db.session.commit()
        return jsonify({"conversation": conv.to_dict()})

    db.session.delete(conv)
    db.session.commit()
    return jsonify({"success": True})


@chat_bp.route("/api/conversations/<int:conv_id>/clear", methods=["POST"])
@login_required
def clear_conversation(conv_id: int):
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    conv = Conversation.query.filter_by(user_id=user.id, id=conv_id).first()
    if not conv:
        return jsonify({"error": "Conversation not found."}), 404
    Message.query.filter_by(conversation_id=conv.id).delete()
    db.session.commit()
    return jsonify({"success": True})


@chat_bp.route("/api/chat/send", methods=["POST"])
@login_required
def send_chat():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    text = (data.get("message") or "").strip()
    if not text:
        return jsonify({"error": "Message cannot be empty."}), 400

    conv_id = data.get("conversation_id")
    conv = Conversation.query.filter_by(user_id=user.id, id=conv_id).first() if conv_id else None
    if not conv:
        conv = Conversation(user_id=user.id, title=text[:50] + ("..." if len(text) > 50 else ""))
        db.session.add(conv)
        db.session.commit()
    elif conv.title == "New Conversation":
        conv.title = text[:50] + ("..." if len(text) > 50 else "")
        db.session.commit()

    reply = process_user_message(user, conv.id, text, explicit_lang=data.get("language"))
    return jsonify({"conversation": conv.to_dict(), "reply": reply})


@chat_bp.route("/api/chat/stream", methods=["POST"])
@login_required
def stream_chat():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    text = (data.get("message") or "").strip()
    if not text:
        return jsonify({"error": "Message cannot be empty."}), 400

    conv_id = data.get("conversation_id")
    conv = Conversation.query.filter_by(user_id=user.id, id=conv_id).first() if conv_id else None
    if not conv:
        conv = Conversation(user_id=user.id, title=text[:50] + ("..." if len(text) > 50 else ""))
        db.session.add(conv)
        db.session.commit()

    reply = process_user_message(user, conv.id, text, explicit_lang=data.get("language"))

    def generate():
        words = reply["content"].split(" ")
        chunk_size = 4
        for i in range(0, len(words), chunk_size):
            piece = " ".join(words[i:i + chunk_size]) + (" " if i + chunk_size < len(words) else "")
            yield f"data: {json.dumps({'delta': piece})}\n\n"
            time.sleep(0.015)
        yield f"data: {json.dumps({'done': True, 'conversation': conv.to_dict(), 'reply': reply})}\n\n"

    return Response(stream_with_context(generate()), mimetype="text/event-stream")


@chat_bp.route("/api/chat/regenerate", methods=["POST"])
@login_required
def regenerate_chat():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    conv_id = data.get("conversation_id")
    conv = Conversation.query.filter_by(user_id=user.id, id=conv_id).first()
    if not conv:
        return jsonify({"error": "Conversation not found."}), 404

    last_user = (
        Message.query.filter_by(conversation_id=conv.id, role="user")
        .order_by(Message.created_at.desc())
        .first()
    )
    if not last_user:
        return jsonify({"error": "No user message to regenerate from."}), 400

    last_assistant = (
        Message.query.filter_by(conversation_id=conv.id, role="assistant")
        .order_by(Message.created_at.desc())
        .first()
    )
    if last_assistant and last_assistant.created_at >= last_user.created_at:
        db.session.delete(last_assistant)
        db.session.commit()

    reply = process_user_message(user, conv.id, last_user.content)
    return jsonify({"reply": reply})


@chat_bp.route("/api/agent/what-now", methods=["POST"])
@login_required
def what_should_i_do_now():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    prefs = user.preferences.to_dict() if user.preferences else {}
    today = date.today()
    sched = DailySchedule.query.filter_by(user_id=user.id, schedule_date=today).first()
    acts = [a.to_dict() for a in sched.activities] if sched else []
    tasks = [t.to_dict() for t in Task.query.filter_by(user_id=user.id).all()]
    rec = recommend_what_to_do_now(tasks, acts, prefs)
    return jsonify(rec)


@chat_bp.route("/api/agent/what-if", methods=["POST"])
@login_required
def what_if_planner():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    scenario = (data.get("scenario") or "").strip()
    if not scenario:
        return jsonify({"error": "Please enter a What-If scenario."}), 400
    today = date.today()
    sched = DailySchedule.query.filter_by(user_id=user.id, schedule_date=today).first()
    acts = [a.to_dict() for a in sched.activities] if sched else []
    tasks = [t.to_dict() for t in Task.query.filter_by(user_id=user.id).all()]
    return jsonify(simulate_what_if(scenario, acts, tasks))


@chat_bp.route("/api/agent/emergency-mode", methods=["POST"])
@login_required
def toggle_emergency_mode():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    user = current_user()
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get("enabled", True))
    agent_tools.update_user_preferences(user.id, emergency_mode=enabled)
    mode = "Emergency" if enabled else "Standard"
    plan_res = agent_tools.create_daily_plan(user.id, mode=mode)
    return jsonify({"emergency_mode": enabled, "schedule": plan_res["schedule"]})


@chat_bp.route("/api/agent/actions", methods=["GET"])
@login_required
def list_agent_actions():
    user = current_user()
    rows = AgentAction.query.filter_by(user_id=user.id).order_by(AgentAction.created_at.desc()).limit(25).all()
    return jsonify({"actions": [a.to_dict() for a in rows]})


@chat_bp.route("/api/voice/tts-clean", methods=["POST"])
@login_required
def tts_clean():
    if not validate_csrf():
        return jsonify({"error": "Invalid CSRF token"}), 403
    data = request.get_json(silent=True) or {}
    lang = data.get("language", "en")
    cfg = get_voice_config(lang)
    cfg["speech_text"] = prepare_text_for_speech(data.get("text", ""))
    return jsonify(cfg)
