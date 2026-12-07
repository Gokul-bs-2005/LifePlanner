import io
import json
from datetime import datetime, timedelta
import pytest
from app import create_app
from models import db


@pytest.fixture
def client():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def register_and_login(client, email="user1@test.com", username="user1", password="Password123"):
    client.post("/register", data={
        "full_name": "Test User",
        "username": username,
        "email": email,
        "password": password,
        "occupation": "Student",
        "preferred_language": "en",
    }, follow_redirects=True)
    return client.post("/login", data={"email": email, "password": password}, follow_redirects=True)


def test_auth_and_data_isolation(client):
    res = register_and_login(client, "alice@test.com", "alice")
    assert res.status_code == 200

    # Alice creates a task
    t_res = client.post("/api/tasks", json={"title": "Alice Private Task", "priority": "High"})
    assert t_res.status_code == 201
    task_id = t_res.get_json()["task"]["id"]

    # Bob registers and logs in
    client.get("/logout")
    register_and_login(client, "bob@test.com", "bob")

    # Bob must not see or delete Alice's task
    bob_tasks = client.get("/api/tasks").get_json()["pending"]
    assert all(t["id"] != task_id for t in bob_tasks)
    del_res = client.delete(f"/api/tasks/{task_id}")
    assert del_res.status_code == 404


def test_briefing_alerts_only_urgent_or_due_soon_tasks(client):
    register_and_login(client)
    now = datetime.now()
    tasks = [
        {"title": "Due soon", "priority": "Medium", "due_date": (now + timedelta(hours=12)).isoformat()},
        {"title": "Overdue", "priority": "Low", "due_date": (now - timedelta(hours=2)).isoformat()},
        {"title": "Critical", "priority": "Critical", "due_date": (now + timedelta(days=3)).isoformat()},
        {"title": "Later", "priority": "High", "due_date": (now + timedelta(days=3)).isoformat()},
    ]
    for task in tasks:
        assert client.post("/api/tasks", json=task).status_code == 201

    response = client.get("/api/briefing")

    assert response.status_code == 200
    alerts = response.get_json()["immediate_alerts"]
    assert {alert["title"] for alert in alerts} == {"Due soon", "Overdue", "Critical"}
    assert next(alert for alert in alerts if alert["title"] == "Overdue")["reason"] == "Overdue"


def test_ai_chat_multilingual_and_tools(client):
    register_and_login(client)
    resp = client.post("/api/chat/send", json={
        "message": "Naanu ivattu college ge hogbeku, evening assignments complete madbeku."
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["reply"]["metadata"]["detected_language"] == "kn"
    assert "create_task" in data["reply"]["metadata"]["tools_executed"]


def test_chat_explains_when_open_ended_answers_are_unavailable(client):
    register_and_login(client)
    client.application.config["LLM_PROVIDER"] = "gemini"
    resp = client.post("/api/chat/send", json={"message": "What is photosynthesis?"})

    assert resp.status_code == 200
    reply = resp.get_json()["reply"]
    assert "Gemini is selected" in reply["content"]
    assert "LLM_API_KEY" in reply["content"]
    assert "free time today" not in reply["content"]
    assert reply["metadata"]["ai_source"] == "rule_based_engine"


def test_bus_ticket_requests_link_to_official_operator_sites_without_calling_llm(client, monkeypatch):
    register_and_login(client)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Bus search handoff must not call the LLM.")

    monkeypatch.setattr("services.ai_agent._call_configured_llm", fail_if_called)
    response = client.post("/api/chat/send", json={
        "message": "Find bus tickets from Bengaluru to Hyderabad for tomorrow."
    })

    assert response.status_code == 200
    reply = response.get_json()["reply"]
    assert "can't check live schedules, fares, or seat availability" in reply["content"]
    assert reply["metadata"]["tools_executed"] == ["open_bus_booking_sites"]
    providers = reply["metadata"]["cards"][0]["data"]["providers"]
    assert providers == [
        {"name": "Karnataka KSRTC", "url": "https://ksrtc.in/"},
        {
            "name": "APSRTC",
            "url": "https://www.apsrtconline.in/oprs-web/avail/services.do",
        },
    ]


def test_ollama_answers_without_an_api_key(client, monkeypatch):
    register_and_login(client)
    client.application.config.update({
        "LLM_PROVIDER": "ollama",
        "LLM_API_KEY": "",
        "LLM_MODEL": "llama3.2",
        "LLM_BASE_URL": "http://localhost:11434",
    })
    request_data = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": "Photosynthesis converts light into chemical energy."}}

    def fake_post(url, json, timeout):
        request_data.update({"url": url, "json": json})
        return FakeResponse()

    monkeypatch.setattr("services.ai_agent.requests.post", fake_post)
    resp = client.post("/api/chat/send", json={"message": "What is photosynthesis?"})

    assert resp.status_code == 200
    reply = resp.get_json()["reply"]
    assert reply["content"] == "Photosynthesis converts light into chemical energy."
    assert reply["metadata"]["ai_source"] == "llm"
    assert request_data["url"] == "http://localhost:11434/api/chat"
    assert request_data["json"]["model"] == "llama3.2"
    assert request_data["json"]["stream"] is False


def test_planner_calendar_conflict_habits_finance_and_upload(client):
    register_and_login(client)

    # Daily plan generation
    plan = client.post("/api/planner/generate", json={"horizon": "daily", "mode": "Standard"})
    assert plan.status_code == 200
    assert len(plan.get_json()["schedule"]["activities"]) > 0

    # Calendar conflict detection
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    client.post("/api/calendar/events", json={
        "title": "Meeting 1",
        "start_datetime": now.isoformat(),
        "end_datetime": (now + timedelta(hours=1)).isoformat(),
    })
    ev2 = client.post("/api/calendar/events", json={
        "title": "Meeting 2",
        "start_datetime": (now + timedelta(minutes=30)).isoformat(),
        "end_datetime": (now + timedelta(hours=2)).isoformat(),
    })
    assert ev2.status_code == 201
    assert ev2.get_json()["has_conflict"] is True

    # Habits & Finance & Insights
    h = client.post("/api/habits", json={"name": "Read 20 mins"}).get_json()["habit"]
    chk = client.post(f"/api/habits/{h['id']}/checkin")
    assert chk.get_json()["habit"]["current_streak"] == 1

    client.post("/api/finance/expense", json={"title": "Lunch", "category": "Food", "amount": 250})
    fin = client.get("/api/finance").get_json()
    assert fin["total_expense"] == 250.0

    ins = client.get("/api/insights")
    assert ins.status_code == 200

    # File upload
    up = client.post("/api/files/upload", data={
        "file": (io.BytesIO(b"Submit AI assignment by 2026-12-10\nPrepare exam notes"), "schedule.txt")
    }, content_type="multipart/form-data")
    assert up.status_code == 201
    assert len(up.get_json()["document"]["extracted_tasks"]) >= 1
