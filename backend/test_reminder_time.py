"""Run with: python -m unittest"""

import unittest
from datetime import datetime

from reminder_time import parse_reminder_time, wants_reminder

NOW = datetime(2026, 1, 7, 15, 0)        # a Wednesday, 3 pm


class ReminderTimeTest(unittest.TestCase):
    def check(self, text, *expected):
        self.assertEqual(parse_reminder_time(text, NOW), datetime(*expected), text)

    def test_times(self):
        self.check("remind me to water the plant at 7 pm", 2026, 1, 7, 19, 0)
        self.check("Water the plant at 7:30 PM", 2026, 1, 7, 19, 30)
        self.check("water it at 19:45", 2026, 1, 7, 19, 45)
        self.check("remind me at 9 am", 2026, 1, 8, 9, 0)
        self.check("remind me at 12 am", 2026, 1, 8, 0, 0)
        self.check("remind me at 7 in the evening", 2026, 1, 7, 19, 0)

    def test_relative(self):
        self.check("Remind me to water the cacti in 2 hours", 2026, 1, 7, 17, 0)
        self.check("remind me in 45 minutes", 2026, 1, 7, 15, 45)
        self.check("remind me in an hour", 2026, 1, 7, 16, 0)
        self.check("remind me in half an hour", 2026, 1, 7, 15, 30)

    def test_days(self):
        self.check("water the plant tomorrow morning", 2026, 1, 8, 8, 0)
        self.check("remind me tomorrow at 6 pm", 2026, 1, 8, 18, 0)
        self.check("remind me on Friday at 10 am", 2026, 1, 9, 10, 0)
        self.check("remind me on Wednesday at 10 am", 2026, 1, 14, 10, 0)
        self.check("water the plants tonight", 2026, 1, 7, 20, 0)

    def test_no_time(self):
        for text in ("remind me to water the plant", "remind me at 25:00",
                     "remind me today at 9 am"):
            self.assertIsNone(parse_reminder_time(text, NOW), text)

    def test_intent(self):
        for text in ("remind me to water the plant", "water the plant at 7 pm"):
            self.assertTrue(wants_reminder(text, NOW), text)
        for text in ("How often should I water my plant?",
                     "should I water plants at 7 pm", "is bamboo sustainable?",
                     "water usage of cotton plants"):
            self.assertFalse(wants_reminder(text, NOW), text)


if __name__ == "__main__":
    unittest.main()
