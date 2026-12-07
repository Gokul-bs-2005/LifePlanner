# BTAM531 – Artificial Intelligence (CIA-3 Project Report)

**Project Title:** LifePilot AI – Intelligent Personal Life Management & Autonomous AI Assistant  
**Programming Language:** Python 3 (Flask, SQLAlchemy ORM, HTML5/CSS3/JS, Bootstrap 5, Chart.js)  
**Assessment:** CIA-3 – Design and Development of an Intelligent AI Agent

---

## 1. Executive Summary & Problem Statement
Traditional to-do apps and calendars require manual data entry and fail when real-life circumstances change (unexpected meetings, low energy, approaching exams, or mixed-language communication). **LifePilot AI** solves this by acting as an autonomous personal life agent modeled on the classic **Perception → Reasoning → Planning → Action → Learning → Feedback** AI agent architecture.

## 2. System Architecture
The application follows a clean layered architecture:
- **Presentation Layer (`templates/`, `static/`)**: Responsive ChatGPT-Agent-style 3-panel SPA with Light/Dark themes, Chart.js analytics, drag-and-drop timetable, and Web Speech API multilingual voice input/output.
- **API & Security Layer (`routes/`)**: RESTful Flask blueprints with session authentication, Werkzeug password hashing, CSRF token validation, secure file upload checks, and strict per-user data isolation.
- **Autonomous Agent & Intelligence Layer (`services/`, `tools/`)**:
  - `ai_agent.py`: Orchestrates LLM API calls (via environment variables) with an intelligent rule-based fallback.
  - `decision_engine.py`: Situation analysis, urgency/importance scoring, conflict detection, *What Should I Do Now?*, and *What If?* simulation.
  - `planner_engine.py`: Constraint-based daily/weekly/monthly timetable synthesis and dynamic rescheduling.
  - `language_service.py`: Supports 14+ languages (English, Kannada, Hindi, Tamil, Telugu, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Urdu, Spanish, French, German) including mixed-language Kanglish/Hinglish parsing.
  - `agent_tools.py`: 16 executable Python tools logged in `AgentAction`.
- **Persistence Layer (`models/`)**: 21 normalized SQLAlchemy ORM tables backed by SQLite locally and ready for PostgreSQL migration.

## 3. AI Agent Concepts Demonstrated (Viva Reference)
| AI Concept | Module | How It Works in LifePilot AI |
|---|---|---|
| **Perception** | `language_service.py`, `decision_engine.py` | Detects user language/script & mixed-language phrases; extracts stress, fatigue, exam urgency, and available free hours. |
| **Reasoning** | `decision_engine.py` | Computes multi-factor task priority scores (deadline proximity, priority weight, dependencies, postponements, energy level) with explainable reasons. |
| **Planning** | `planner_engine.py` | Generates conflict-free daily, weekly, and monthly schedules respecting wake/sleep, meals, commute, fixed events, and Emergency/Light/ExamFocus modes. |
| **Action** | `tools/agent_tools.py` | Selects and runs 16 Python tools (`create_task`, `create_daily_plan`, `reschedule_task`, `create_reminder`, `track_habit`, `analyze_expenses`, etc.) with confirmation for destructive operations. |
| **Learning & Adaptation** | `memory_service.py` | Extracts recurring user facts (e.g., college schedule, peak focus window) into `UserMemory` and adapts future plans. |
| **Feedback** | `analytics_service.py` | Analyzes completed vs. overdue/postponed tasks, habit streaks, and spending to generate Weekly Life Reviews and actionable recommendations. |

## 4. Database Schema (21 Tables)
`Users`, `UserPreferences`, `UserMemory`, `Conversations`, `Messages`, `AgentActions`, `Tasks`, `Subtasks`, `DailySchedules`, `ScheduleActivities`, `CalendarEvents`, `Reminders`, `Goals`, `Habits`, `HabitRecords`, `Income`, `Expenses`, `Budgets`, `UploadedDocuments`, `Notifications`, `WeeklyReports`.

## 5. Testing & Verification
- **Unit Tests (`tests/test_engines.py`)**: Validates multilingual & Kanglish detection, voice text cleanup, available-time math, task scoring, situation analysis, non-overlapping schedule generation, missed-task rescheduling, and What-If simulation.
- **Integration Tests (`tests/test_app.py`)**: Validates registration/login, cross-user data isolation, multilingual chat tool execution, planner generation, calendar conflict detection, habit check-ins, finance tracking, analytics, and file upload task extraction.

## 6. Viva Q&A Preparation
1. **Why is LifePilot AI an Agent and not a standard chatbot?**  
   It maintains persistent state in 21 DB tables, perceives real-time constraints, reasons over priorities, invokes 16 Python tools (`agent_tools.py`) to mutate schedules/tasks/reminders, and logs every action in `AgentAction`.
2. **How does it work without a paid LLM API key?**  
   If `LLM_API_KEY` is unset or unreachable, `ai_agent.py` seamlessly falls back to `decision_engine.py` + `language_service.py` + `planner_engine.py` so all core planning, rescheduling, and multilingual workflows remain 100% functional.
3. **How is user privacy protected?**  
   Passwords use Werkzeug PBKDF2 hashing, all state-changing endpoints validate CSRF tokens, and every query filters strictly by `current_user().id`.
