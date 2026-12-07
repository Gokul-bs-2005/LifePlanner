import unittest
from datetime import datetime, date, timedelta
from services.language_service import detect_language, normalize_mixed_text, get_greeting
from services.voice_service import get_voice_config, prepare_text_for_speech
from services.decision_engine import (
    calculate_available_minutes,
    score_task,
    analyze_human_situation,
    recommend_what_to_do_now,
    simulate_what_if,
)
from services.planner_engine import generate_daily_plan_blocks, reschedule_missed_task


class TestMultilingualAndVoice(unittest.TestCase):
    def test_detect_kannada_mixed(self):
        lang, is_mixed = detect_language("Naanu ivattu college ge hogbeku, evening assignments complete madbeku.")
        self.assertEqual(lang, "kn")
        self.assertTrue(is_mixed)
        norm = normalize_mixed_text("Naanu ivattu college ge hogbeku")
        self.assertIn("today", norm)

    def test_detect_unicode_scripts(self):
        lang_hi, mixed_hi = detect_language("आज मुझे परीक्षा की तैयारी करनी है")
        self.assertEqual(lang_hi, "hi")
        self.assertFalse(mixed_hi)

        lang_kn, _ = detect_language("ಇಂದು ನನಗೆ ಕಾಲೇಜು ಇದೆ")
        self.assertEqual(lang_kn, "kn")

    def test_voice_config_and_cleanup(self):
        cfg = get_voice_config("kn")
        self.assertEqual(cfg["bcp47"], "kn-IN")
        cleaned = prepare_text_for_speech("**Hello** | Time | Activity |")
        self.assertNotIn("**", cleaned)
        self.assertIn("Hello", cleaned)

    def test_greeting_localization(self):
        g = get_greeting("hi", "Aarav")
        self.assertIn("Aarav", g)


class TestDecisionAndPlannerEngines(unittest.TestCase):
    def test_available_time_calculation(self):
        avail = calculate_available_minutes(
            wake_time="06:30",
            sleep_time="22:30",
            fixed_events=[{"start_minutes": 9 * 60, "end_minutes": 12 * 60}],
            travel_minutes=30,
        )
        self.assertGreater(avail["free_minutes"], 0)
        self.assertEqual(avail["committed_minutes"], 180)

    def test_task_scoring_and_situation_analysis(self):
        now = datetime.now()
        tasks = [
            {"id": 1, "title": "Exam Prep", "priority": "Critical", "due_date": (now + timedelta(hours=8)).isoformat(), "estimated_minutes": 90, "status": "Pending"},
            {"id": 2, "title": "Clean Desk", "priority": "Low", "estimated_minutes": 20, "status": "Pending", "postpone_count": 3},
        ]
        s1 = score_task(tasks[0], now=now)
        s2 = score_task(tasks[1], now=now)
        self.assertGreater(s1["score"], s2["score"])

        sit = analyze_human_situation("I am exhausted today and have an exam tomorrow", tasks, [], {"wake_time": "06:30", "sleep_time": "22:30"})
        self.assertTrue(sit["signals"]["is_exhausted"])
        self.assertEqual(sit["recommended_mode"], "Light")

    def test_daily_plan_non_overlapping_and_reschedule(self):
        tasks = [
            {"id": 1, "title": "Study AI", "priority": "High", "category": "Study", "estimated_minutes": 60, "status": "Pending", "is_flexible": True},
        ]
        prefs = {"wake_time": "06:30", "sleep_time": "22:30", "work_start": "09:00", "work_end": "17:00", "daily_travel_minutes": 30, "life_modes": ["Student"]}
        blocks = generate_daily_plan_blocks(date.today(), prefs, tasks, [])
        self.assertGreaterEqual(len(blocks), 4)

        resched = reschedule_missed_task({"title": "Assignment 4", "estimated_minutes": 45}, blocks, current_hhmm="15:00")
        self.assertIn("message", resched)

    def test_what_if_and_what_now(self):
        acts = [{"title": "Morning Study", "category": "Study", "start_time": "08:00", "end_time": "09:00", "priority": "High", "status": "Pending", "is_fixed": False}]
        sim = simulate_what_if("What if I wake up two hours late tomorrow?", acts, [])
        self.assertTrue(sim["requires_approval"])
        self.assertEqual(sim["simulated_activities"][0]["start_time"], "10:00")

        rec = recommend_what_to_do_now([{"id": 1, "title": "Revise Notes", "priority": "High", "estimated_minutes": 30, "status": "Pending"}], [], {})
        self.assertEqual(rec["recommendation"], "Revise Notes")


if __name__ == "__main__":
    unittest.main()
