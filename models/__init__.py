from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.user import User, UserPreferences, UserMemory  # noqa: E402, F401
from models.chat import Conversation, Message, AgentAction  # noqa: E402, F401
from models.planning import (  # noqa: E402, F401
    Task,
    Subtask,
    DailySchedule,
    ScheduleActivity,
    CalendarEvent,
    Reminder,
)
from models.life import (  # noqa: E402, F401
    Goal,
    Habit,
    HabitRecord,
    Income,
    Expense,
    Budget,
)
from models.system import (  # noqa: E402, F401
    UploadedDocument,
    Notification,
    WeeklyReport,
)
