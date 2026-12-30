"""
The appointments of today, for the command "calendar" and the morning report. Their titles are read in German, without
the times.
CALENDAR_URL in the .env file is the secret iCal address of a Google calendar, which can only be read with it.
"""
import os
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from jarvis import replies
from jarvis.core.report import Report
from jarvis.Jarvis import jarvis
from shared.utils import Warn

SLOWER = 1.2  # How much longer the sounds are than in short answers
REQUEST_TIMEOUT = (3, 10)  # Seconds to connect / to answer. A calendar of many years is big
WEEKDAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
# For the voice
SPOKEN = [
    (r"https?://\S+", ""),
    (r"\b(\d{1,2})[:.](\d{2}) ?(Uhr|h)\b|\b(\d{1,2}):(\d{2})\b",
     lambda match: f"{match[1] or match[4]} Uhr {(match[2] or match[5]).lstrip('0')}"),
    (r"\bDr\.", "Doktor"),
    (r"\bGeb\.", "Geburtstag"),
    (r"&", " und "),
    (r"\s[-–—|]\s", ", "),
    (r"[^\w\s.,!?'’:;+%€-]", " "),  # Emojis, brackets
]


class Event:
    def __init__(self, lines):
        self._values, self._zones = {}, {}
        self._excluded = set()
        for line in lines:
            # DTSTART;TZID=Europe/Berlin:20261230T080000
            match = re.match(r'([\w-]+)((?:;[\w-]+=(?:"[^"]*"|[^";:]*))*):(.*)', line)
            if not match:
                continue
            name, parameters, value = match.groups()
            zone = re.search(r'TZID="?([^";]+)', parameters)
            if name == "EXDATE":
                self._excluded |= {self._read_time(text, zone and zone[1])[0] for text in value.split(",")}
            else:
                self._values.setdefault(name, value)
                self._zones[name] = zone and zone[1]
        self.id = self._values.get("UID")
        self.is_cancelled = self._values.get("STATUS") == "CANCELLED"
        self.rule = dict(part.split("=", 1) for part in self._values.get("RRULE", "").split(";") if "=" in part)
        self.start, start_time = self._get_time("DTSTART")
        self._extra_days = 0  # Of an event that takes longer than one day
        if "DTEND" in self._values:
            end, end_time = self._get_time("DTEND")
            if end_time is None or end_time == (0, 0):
                end -= timedelta(days=1)  # The end does not belong to it
            self._extra_days = max(0, (end - self.start).days)

    def _get_time(self, name):
        return self._read_time(self._values[name], self._zones[name])

    def _read_time(self, text, zone):
        """The day, and the hour and minute or None. A repeated event is always on the days of its own time zone."""
        if "T" not in text:
            return datetime.strptime(text[:8], "%Y%m%d").date(), None
        time = datetime.strptime(text[:15], "%Y%m%dT%H%M%S")
        if text.endswith("Z"):
            time = time.replace(tzinfo=timezone.utc).astimezone()
        elif zone and "RRULE" not in self._values:
            time = time.replace(tzinfo=ZoneInfo(zone)).astimezone()
        return time.date(), (time.hour, time.minute)

    @property
    def replaced_day(self):
        """If this is a changed event of a series, the day it had before."""
        return self._get_time("RECURRENCE-ID")[0] if "RECURRENCE-ID" in self._values else None

    @property
    def title(self):
        return re.sub(r"\\(.)", lambda match: " " if match[1] in "nN" else match[1], self._values.get("SUMMARY", "")).strip()

    def exclude(self, day):
        self._excluded.add(day)

    def is_on(self, day):
        return any(self._starts_on(day - timedelta(days=days)) for days in range(self._extra_days + 1))

    def _starts_on(self, day):
        if day in self._excluded:
            return False
        if not self.rule:
            return day == self.start
        if day < self.start or not self._fits_rule(day):
            return False
        if "UNTIL" in self.rule and day > self._read_time(self.rule["UNTIL"], None)[0]:
            return False
        if "COUNT" in self.rule:
            earlier = (self.start + timedelta(days=days) for days in range((day - self.start).days))
            return sum(map(self._fits_rule, earlier)) < int(self.rule["COUNT"])
        return True

    def _fits_rule(self, day):
        """Whether the series has an event on this day, no matter when it ends."""
        start, rule = self.start, self.rule
        interval = int(rule.get("INTERVAL", 1))
        months = (day.year - start.year) * 12 + day.month - start.month
        week_start = WEEKDAYS.index(rule.get("WKST", "MO"))
        frequency = rule.get("FREQ")
        if frequency == "DAILY":
            fits = (day - start).days % interval == 0
        elif frequency == "WEEKLY":
            first, this = (other - timedelta(days=(other.weekday() - week_start) % 7) for other in (start, day))
            fits = (this - first).days // 7 % interval == 0
        elif frequency == "MONTHLY":
            fits = months % interval == 0
        elif frequency == "YEARLY":
            fits = (day.year - start.year) % interval == 0
        else:
            return False
        if "BYMONTH" in rule:
            fits = fits and str(day.month) in rule["BYMONTH"].split(",")
        elif frequency == "YEARLY":
            fits = fits and day.month == start.month
        days_in_month = ((day.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)).day
        if "BYMONTHDAY" in rule:
            fits = fits and {str(day.day), str(day.day - days_in_month - 1)} & set(rule["BYMONTHDAY"].split(","))
        if "BYDAY" in rule:
            name = WEEKDAYS[day.weekday()]
            # "2TU" is the second Tuesday of the month, "-1FR" the last Friday
            names = {name, f"{(day.day - 1) // 7 + 1}{name}", f"{-((days_in_month - day.day) // 7 + 1)}{name}"}
            days = [re.sub(r"^\+", "", text) for text in rule["BYDAY"].split(",")]
            if "BYSETPOS" in rule and len(days) == 1:
                days = [rule["BYSETPOS"] + days[0]]
            fits = fits and names & set(days)
        elif "BYMONTHDAY" not in rule:
            if frequency == "WEEKLY":
                fits = fits and day.weekday() == start.weekday()
            elif frequency in ("MONTHLY", "YEARLY"):
                fits = fits and day.day == start.day
        return bool(fits)


def read_calendar(text, day):
    """The titles of all events on this day: the ones for the whole day first, then in the order of the calendar."""
    lines = re.sub(r"\r?\n[ \t]", "", text).splitlines()  # Long lines are continued in the next one
    events, current, depth = [], None, 0
    for line in lines:
        if line == "BEGIN:VEVENT":
            current, depth = [], 0
        elif line == "END:VEVENT":
            try:
                events.append(Event(current))
            except (ValueError, KeyError) as error:  # One strange event must not hide the others
                Warn(f"Could not read an event of the calendar: {type(error).__name__}")
            current = None
        elif current is not None:
            if line.startswith("BEGIN:"):
                depth += 1  # A reminder, which can have its own description
            elif line.startswith("END:"):
                depth -= 1
            elif depth == 0:
                current.append(line)
    for changed in events:
        if changed.replaced_day:
            for event in events:
                if event.id == changed.id and event.rule:
                    event.exclude(changed.replaced_day)
    titles = [event.title for event in events if not event.is_cancelled and event.title and event.is_on(day)]
    return list(dict.fromkeys(titles))  # Without the same one twice


def for_the_voice(title):
    for pattern, replacement in SPOKEN:
        title = re.sub(pattern, replacement, title)
    title = " ".join(title.split()).strip(" ,;:-_")
    if not re.search(r"\w", title):
        return None  # Only an emoji
    return title if title.endswith((".", "!", "?")) else f"{title}."


def get_appointments():
    response = requests.get(os.environ["CALENDAR_URL"], timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    text = response.content.decode("utf-8")
    if "BEGIN:VCALENDAR" not in text:
        raise ValueError("This is not a calendar")
    return read_calendar(text, date.today())


class Appointments(Report):
    look_up = staticmethod(get_appointments)

    def say(self):
        try:
            titles = self._result.result()
        except Exception as error:  # Without its text, which can contain the secret address
            Warn(f"Could not get the appointments: {type(error).__name__}")
            jarvis.say(replies.NO_CALENDAR, slower=SLOWER)
            return
        titles = list(filter(None, map(for_the_voice, titles)))
        if not titles:
            jarvis.say(replies.NO_APPOINTMENTS, slower=SLOWER)
        for number, title in enumerate(titles):
            jarvis.say(replies.NEXT_APPOINTMENT if number else replies.FIRST_APPOINTMENT, slower=SLOWER, title=title)
