<<<<<<< https://lifeplanner-6d4n.onrender.com/login >>>>>>
# LifePilot AI – Your Intelligent Personal Life Assistant

**Course:** BTAM531 – Artificial Intelligence | **Assessment:** CIA-3 (Design & Development of an Intelligent AI Agent)

LifePilot AI is a production-style, ChatGPT-Agent-inspired personal life management web application built with **Python, Flask, SQLite/SQLAlchemy, Bootstrap 5, Chart.js, and Web Speech API**. Unlike a simple chatbot or static to-do list, LifePilot AI perceives a user's real-life situation, reasons over deadlines and energy constraints, plans personalized daily/weekly/monthly schedules, executes internal Python tools, learns user preferences into persistent memory, and dynamically adapts plans when circumstances change.

---

## Architecture Overview

![LifePilot AI Architecture](static/images/architecture_diagram.png)

### AI Agent Workflow (CIA-3 Core Concepts)
1. **Perception (`services/language_service.py`, `services/decision_engine.py`)**: Detects language across 14+ languages (including mixed-language inputs like Kanglish/Hinglish), extracts emotional/energy signals (`exhausted`, `overwhelmed`, `exam`), and measures available free time.
2. **Reasoning (`services/decision_engine.py`)**: Scores tasks by deadline urgency, priority, duration, dependencies, and postponement history; detects schedule conflicts and overloaded days.
3. **Planning (`services/planner_engine.py`)**: Generates non-overlapping daily, weekly, and monthly timetables with protected meals, breaks, commute, and sleep windows.
4. **Action (`tools/agent_tools.py`)**: Executes 16 real Python tools (`create_task`, `create_daily_plan`, `reschedule_task`, `create_reminder`, `track_habit`, `analyze_expenses`, etc.) with confirmation gates for destructive actions and full `AgentAction` audit logging.
5. **Learning & Adaptation (`services/memory_service.py`)**: Captures user-approved lifestyle facts (occupation, peak focus hours, wake times) into `UserMemory`.
6. **Feedback (`services/analytics_service.py`)**: Tracks completed vs. missed/postponed tasks, generates Chart.js Life Insights, and produces Weekly Life Reviews.

---

## Quick Start (VS Code / Local Terminal)

### 1. Create Virtual Environment & Install Dependencies
```bash
cd LifePilot-AI
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
```
Edit `.env` to set `SECRET_KEY` and (optionally) your LLM API credentials:
- `LLM_PROVIDER=gemini` (or `openai` / `custom` / `ollama`)
- `LLM_API_KEY=your_api_key_here`
- `LLM_MODEL=gemini-flash-lite-latest` (or `gpt-4o-mini`)

> **No hosted API key?** Use Ollama locally: install Ollama, run `ollama pull llama3.2`, then set `LLM_PROVIDER=ollama`, `LLM_MODEL=llama3.2`, and `LLM_BASE_URL=http://localhost:11434` in `.env`. Leave `LLM_API_KEY` blank and restart LifePilot. The first model download requires an internet connection.

Built-in rules can also handle supported LifePilot actions such as planning, task prioritization, rescheduling, finance analysis, and What-If simulations. Open-ended answers need either a hosted LLM API key or a running local Ollama model.

### Bus ticket handoff
Ask LifePilot to find or book bus tickets and it will link to the official Karnataka KSRTC and APSRTC booking sites. LifePilot does not fetch live schedules, fares, or seat availability; enter your route and travel date on the operator site and complete any booking and payment there.

### 3. Run the Application
```bash
python app.py
```
Open **http://127.0.0.1:5000** in your browser. The SQLite database (`database/lifepilot.db`) and demo account are created automatically on first launch.

### 4. Demo Login Credentials
- **Email:** `demo@lifepilot.ai`
- **Password:** `DemoPass@123`

### 5. Run Tests
```bash
# Run pure-Python AI engine unit tests
python -m unittest tests/test_engines.py

# Run full Flask + SQLAlchemy integration tests
pytest
```

---

## PostgreSQL Migration
To migrate from SQLite to PostgreSQL in production, set `DATABASE_URL` in `.env`:
```env
DATABASE_URL=postgresql://username:password@localhost:5432/lifepilot
```
SQLAlchemy ORM handles schema creation (`db.create_all()`) seamlessly across both engines.
