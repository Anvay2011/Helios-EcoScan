"""Turn phrases like "remind me to water the plant at 7 pm" into a time."""

import re
from datetime import datetime, timedelta
from typing import Optional

import dateparser

UNITS = {"min": "minutes", "minute": "minutes", "hour": "hours", "hr": "hours",
         "day": "days", "week": "weeks"}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
        "sunday"]
# Used when someone names part of a day but no clock time.
DAY_PARTS = {"morning": 8, "noon": 12, "afternoon": 15, "evening": 18,
             "tonight": 20, "night": 20}

RELATIVE = re.compile(
    r"\bin\s+(\d+|an?|half an)\s+(min|minute|hour|hr|day|week)s?\b", re.I)
CLOCK = re.compile(
    r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)(?!\w)"   # 7 pm, 7:30 pm
    r"|\b(\d{1,2}):(\d{2})\b"                                    # 19:30
    r"|\bat\s+(\d{1,2})\b(?!:|\s*(?:[ap]\.?m\b|%|plants?|ml|litres?|cups?))", # at 7
    re.I)

QUESTION = re.compile(
    r"^\s*(how|when|what|why|which|should|can|could|is|are|do|does|will)\b", re.I)
REMINDER_WORDS = re.compile(r"\b(remind(er|ers)?|schedule)\b", re.I)
WATERING = re.compile(r"\bwater(ing)?\b", re.I)


def parse_reminder_time(text: str, now: Optional[datetime] = None
                        ) -> Optional[datetime]:
    """Return the future time a message asks for, or None if it names none."""
    now = now or datetime.now()

    relative = RELATIVE.search(text)
    if relative:
        amount, unit = relative.group(1).lower(), relative.group(2).lower()
        number = 0.5 if amount == "half an" else 1 if amount in ("a", "an") else int(amount)
        try:
            return now + timedelta(**{UNITS[unit]: number})
        except OverflowError:
            return None

    lower = text.lower()
    day_offset = None
    if re.search(r"\bday after tomorrow\b", lower):
        day_offset = 2
    elif re.search(r"\b(tomorrow|tmrw)\b", lower):
        day_offset = 1
    elif re.search(r"\b(today|tonight)\b", lower):
        day_offset = 0
    else:
        for index, name in enumerate(DAYS):
            if re.search(rf"\b{name}\b", lower):
                day_offset = (index - now.weekday()) % 7
                break

    part_hour = next((hour for part, hour in DAY_PARTS.items()
                      if re.search(rf"\b{part}\b", lower)), None)

    hour, minute = None, 0
    clock = CLOCK.search(text)
    if clock:
        if clock.group(1):
            hour, minute = int(clock.group(1)), int(clock.group(2) or 0)
            if not 1 <= hour <= 12:
                return None
            hour = hour % 12 + (12 if clock.group(3).lower().startswith("p") else 0)
        elif clock.group(4):
            hour, minute = int(clock.group(4)), int(clock.group(5))
        else:
            hour = int(clock.group(6))
        # "at 7 in the evening" means 19:00
        if not clock.group(1) and hour < 12 and part_hour and part_hour >= 12:
            hour += 12
        if hour > 23 or minute > 59:
            return None
    elif part_hour is not None:
        hour = part_hour
    elif day_offset is not None:
        hour = 9                                   # "tomorrow", with no time

    if hour is not None:
        when = (now + timedelta(days=day_offset or 0)).replace(
            hour=hour, minute=minute, second=0, microsecond=0)
        if when <= now:
            if day_offset == 0 and re.search(r"\b(today|tonight)\b", lower):
                return None                        # already gone
            when += timedelta(days=7 if day_offset is not None else 1)
        return when

    # A bare date such as "25 December". Whole sentences don't parse here.
    when = dateparser.parse(text, settings={
        "RELATIVE_BASE": now, "PREFER_DATES_FROM": "future"})
    return when if when and when > now else None


def wants_reminder(text: str, now: Optional[datetime] = None) -> bool:
    """True for "remind me ..." and for "water the plant at 7 pm".

    "How often should I water my plant?" is a question, not a reminder.
    """
    if REMINDER_WORDS.search(text):
        return True
    if QUESTION.search(text) or "?" in text or not WATERING.search(text):
        return False
    return parse_reminder_time(text, now) is not None
