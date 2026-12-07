from datetime import date, datetime, timedelta
from models import db
from models.user import User, UserPreferences, UserMemory
from models.planning import Task, Subtask, DailySchedule, ScheduleActivity, CalendarEvent, Reminder
from models.life import Goal, Habit, HabitRecord, Income, Expense, Budget
from models.chat import Conversation, Message
from services.planner_engine import generate_daily_plan_blocks


def seed_demo_data() -> User:
    """Create a realistic demo user with sample data if not already present."""
    existing = User.query.filter_by(email="demo@lifepilot.ai").first()
    if existing:
        return existing

    user = User(
        username="aarav_demo",
        email="demo@lifepilot.ai",
        full_name="Aarav Sharma",
    )
    user.set_password("DemoPass@123")
    db.session.add(user)
    db.session.flush()

    prefs = UserPreferences(
        user_id=user.id,
        preferred_language="en",
        timezone="Asia/Kolkata",
        theme="dark",
        occupation="Final Year B.Tech Student & Part-time Intern",
        age_group="18-24",
        life_modes='["Student", "Personal", "Job Seeker"]',
        wake_time="06:30",
        sleep_time="22:30",
        work_start="09:00",
        work_end="16:30",
        daily_travel_minutes=30,
        preferred_work_style="morning",
        energy_level="medium",
    )
    db.session.add(prefs)

    # Personal Knowledge Memory
    memories = [
        UserMemory(user_id=user.id, category="academic", key="course_code", value="BTAM531 – Artificial Intelligence"),
        UserMemory(user_id=user.id, category="preferences", key="peak_focus_window", value="Morning 7:00 AM – 10:30 AM"),
        UserMemory(user_id=user.id, category="routine", key="commute_time", value="30 minutes to college"),
    ]
    db.session.add_all(memories)

    now = datetime.now()
    today = date.today()

    # Tasks
    t1 = Task(
        user_id=user.id,
        title="Prepare BTAM531 CIA-3 AI Agent Viva Presentation",
        description="Review perception, reasoning, planning, action, learning & feedback loop.",
        category="Study",
        priority="Critical",
        status="In Progress",
        due_date=now + timedelta(days=1, hours=4),
        estimated_minutes=60,
        completion_pct=45,
        is_flexible=False,
    )
    t2 = Task(
        user_id=user.id,
        title="Complete Machine Learning Lab Assignment 4",
        description="Implement decision tree evaluation metrics and submit PDF.",
        category="Study",
        priority="High",
        status="Pending",
        due_date=now + timedelta(days=2),
        estimated_minutes=45,
        postpone_count=2,
    )
    t3 = Task(
        user_id=user.id,
        title="Update Resume & Apply to 2 Python Internships",
        description="Tailor project bullets for LifePilot AI.",
        category="Work",
        priority="High",
        status="Pending",
        due_date=now + timedelta(days=4),
        estimated_minutes=45,
    )
    t4 = Task(
        user_id=user.id,
        title="Evening 30-min Brisk Walk / Workout",
        description="Stay active and reduce screen fatigue.",
        category="Health",
        priority="Medium",
        status="Pending",
        estimated_minutes=30,
        is_recurring=True,
        recurrence_rule="daily",
    )
    t5 = Task(
        user_id=user.id,
        title="Organize Study Notes & Weekly Backup",
        description="Sort PDF handouts into folders.",
        category="Personal",
        priority="Low",
        status="Completed",
        completion_pct=100,
        estimated_minutes=25,
        completed_at=now - timedelta(hours=5),
    )
    db.session.add_all([t1, t2, t3, t4, t5])
    db.session.flush()
    db.session.add(Subtask(task_id=t1.id, title="Draw AI Agent architecture diagram", is_completed=True))
    db.session.add(Subtask(task_id=t1.id, title="Practice live multilingual demo", is_completed=False))

    # Calendar Events
    ev1 = CalendarEvent(
        user_id=user.id,
        title="AI & Machine Learning Lecture",
        event_type="Meeting",
        start_datetime=datetime.combine(today, datetime.min.time()) + timedelta(hours=9, minutes=30),
        end_datetime=datetime.combine(today, datetime.min.time()) + timedelta(hours=11, minutes=0),
        location="Room CS-302",
        is_fixed=True,
    )
    ev2 = CalendarEvent(
        user_id=user.id,
        title="Project Mentor Check-in",
        event_type="Appointment",
        start_datetime=datetime.combine(today, datetime.min.time()) + timedelta(hours=15, minutes=0),
        end_datetime=datetime.combine(today, datetime.min.time()) + timedelta(hours=15, minutes=45),
        location="Online / Lab 2",
        is_fixed=True,
    )
    db.session.add_all([ev1, ev2])

    # Reminder
    rem = Reminder(
        user_id=user.id,
        title="Submit ML Lab Assignment 4",
        message="Upload PDF on the student portal before deadline.",
        remind_at=now + timedelta(days=1, hours=2),
    )
    db.session.add(rem)

    # Goals
    g1 = Goal(
        user_id=user.id,
        title="Master Python & AI Agent Engineering",
        description="Build end-to-end Flask + LLM agent projects for placements.",
        horizon="Monthly",
        category="Study",
        milestones_json='[{"title":"Complete Flask APIs","done":true},{"title":"Implement Tool Calling","done":true},{"title":"Deploy Portfolio","done":false}]',
        progress_pct=67,
        target_date=today + timedelta(days=25),
    )
    g2 = Goal(
        user_id=user.id,
        title="Save ₹5,000 Monthly Emergency Fund",
        horizon="Monthly",
        category="Finance",
        milestones_json='[{"title":"Track daily food expenses","done":true},{"title":"Keep dining out under budget","done":false}]',
        progress_pct=50,
        target_date=today + timedelta(days=20),
    )
    db.session.add_all([g1, g2])

    # Habits
    h1 = Habit(user_id=user.id, name="Morning Hydration & Stretch", preferred_time="06:45", target_minutes=15, current_streak=5, best_streak=9)
    h2 = Habit(user_id=user.id, name="30-Min Coding / Placement Prep", preferred_time="18:30", target_minutes=30, current_streak=3, best_streak=7)
    db.session.add_all([h1, h2])
    db.session.flush()
    db.session.add(HabitRecord(habit_id=h1.id, record_date=today - timedelta(days=1), completed=True))
    db.session.add(HabitRecord(habit_id=h2.id, record_date=today - timedelta(days=1), completed=True))

    # Finance
    month_str = today.strftime("%Y-%m")
    db.session.add(Income(user_id=user.id, source="Internship Stipend", amount=15000.0, income_date=today.replace(day=1)))
    db.session.add_all([
        Expense(user_id=user.id, title="College Canteen & Lunch", category="Food", amount=1850.0, expense_date=today - timedelta(days=2)),
        Expense(user_id=user.id, title="Food Delivery (Late Study)", category="Food", amount=1450.0, expense_date=today - timedelta(days=1)),
        Expense(user_id=user.id, title="Metro & Bus Pass", category="Transport", amount=950.0, expense_date=today - timedelta(days=4)),
        Expense(user_id=user.id, title="Cloud & Books", category="Education", amount=1200.0, expense_date=today - timedelta(days=3)),
    ])
    db.session.add_all([
        Budget(user_id=user.id, category="Food", monthly_limit=3500.0, savings_target=5000.0, month_year=month_str),
        Budget(user_id=user.id, category="Transport", monthly_limit=1500.0, savings_target=5000.0, month_year=month_str),
    ])

    # Generate initial Daily Schedule for today
    db.session.flush()
    blocks = generate_daily_plan_blocks(
        today,
        prefs.to_dict(),
        [t.to_dict() for t in [t1, t2, t3, t4]],
        [ev1.to_dict(), ev2.to_dict()],
        [h1.to_dict(), h2.to_dict()],
    )
    sched = DailySchedule(
        user_id=user.id,
        schedule_date=today,
        summary="Balanced Student + Placement Prep schedule with protected breaks.",
        mode="Standard",
    )
    db.session.add(sched)
    db.session.flush()
    for b in blocks:
        db.session.add(ScheduleActivity(schedule_id=sched.id, **b))

    # Welcome Conversation
    conv = Conversation(user_id=user.id, title="Today's Life Plan & Priorities", language="en")
    db.session.add(conv)
    db.session.flush()
    db.session.add(Message(
        conversation_id=conv.id,
        role="assistant",
        content=(
            "Welcome to **LifePilot AI**, Aarav! I've reviewed your schedule, approaching BTAM531 CIA-3 viva, "
            "and pending assignments. Ask me to **plan your day**, **prioritize tasks**, **simulate a What-If change**, "
            "or speak naturally in **English, Kannada, Hindi, Tamil**, or any supported language."
        ),
        language="en",
    ))

    db.session.commit()
    return user
