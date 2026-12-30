from datetime import date, timedelta
from types import SimpleNamespace

import pytest
import requests

from jarvis import replies
from jarvis.core import appointments
from jarvis.core.appointments import Appointments, for_the_voice, read_calendar

TODAY = date(2026, 12, 30)  # A Wednesday


def calendar(*events):
    lines = ["BEGIN:VCALENDAR", "X-WR-TIMEZONE:Europe/Berlin"]
    for event in events:
        lines += ["BEGIN:VEVENT", *event, "END:VEVENT"]
    return "\r\n".join([*lines, "END:VCALENDAR"])


def titles(*events, day=TODAY):
    return read_calendar(calendar(*events), day)


def test_only_the_events_of_today():
    assert titles(["DTSTART;TZID=Europe/Berlin:20261230T080000", "DTEND;TZID=Europe/Berlin:20261230T090000", "SUMMARY:Zahnarzt"],
                  ["DTSTART;VALUE=DATE:20261230", "DTEND;VALUE=DATE:20261231", "SUMMARY:Müll"],
                  ["DTSTART;VALUE=DATE:20261229", "DTEND;VALUE=DATE:20261230", "SUMMARY:Gestern"],
                  ["DTSTART:20261231T080000Z", "SUMMARY:Morgen"]) == ["Zahnarzt", "Müll"]


@pytest.mark.parametrize("day, is_there", [(28, False), (29, True), (30, True), (31, True)])
def test_events_of_several_days(day, is_there):
    vacation = ["DTSTART;VALUE=DATE:20261229", "DTEND;VALUE=DATE:20270101", "SUMMARY:Urlaub"]
    assert bool(titles(vacation, day=date(2026, 12, day))) == is_there


@pytest.mark.parametrize("start, rule, is_there", [
    ("20001230", "FREQ=YEARLY;WKST=MO;INTERVAL=1;BYMONTHDAY=30;BYMONTH=12", True),
    ("20001230", "FREQ=YEARLY;UNTIL=20201231", False),
    ("20261216", "FREQ=WEEKLY;INTERVAL=2", True), ("20261223", "FREQ=WEEKLY;INTERVAL=2", False),
    ("20261201", "FREQ=WEEKLY;BYDAY=MO,WE", True), ("20261209", "FREQ=WEEKLY;COUNT=3", False),
    ("20261209", "FREQ=WEEKLY;COUNT=4", True), ("20260930", "FREQ=MONTHLY", True),
    ("20260128", "FREQ=MONTHLY;BYDAY=-1WE", True), ("20260128", "FREQ=MONTHLY;BYDAY=4WE", False),
    ("20270106", "FREQ=WEEKLY", False)])
def test_repeated_events(start, rule, is_there):
    assert bool(titles([f"DTSTART;TZID=Europe/Berlin:{start}T080000", f"RRULE:{rule}", "SUMMARY:Training"])) == is_there


def test_changes_of_a_series():
    series = ["UID:1", "DTSTART;VALUE=DATE:20261202", "RRULE:FREQ=WEEKLY", "SUMMARY:Training"]
    assert titles(series + ["EXDATE;VALUE=DATE:20261230"]) == []
    moved = ["UID:1", "RECURRENCE-ID;VALUE=DATE:20261230", "DTSTART;VALUE=DATE:20261231", "SUMMARY:Training"]
    assert titles(series, moved) == []
    assert titles(series, moved, day=TODAY + timedelta(days=1)) == ["Training"]


def test_strange_events():
    assert titles(["DTSTART;VALUE=DATE:20261230", "SUMMARY:Abgesagt", "STATUS:CANCELLED"], ["SUMMARY:Without a time"],
                  ["DTSTART;VALUE=DATE:20261230"], ["DTSTART;VALUE=DATE:oops", "SUMMARY:Broken"],
                  ["DTSTART;VALUE=DATE:20261230", "SUMMARY:Brot\\, Milch\\nund ein langer", "  Text",
                   "BEGIN:VALARM", "SUMMARY:Reminder", "END:VALARM"],
                  ["DTSTART;VALUE=DATE:20261230", "SUMMARY:Einmal"], ["DTSTART;VALUE=DATE:20261230", "SUMMARY:Einmal"]
                  ) == ["Brot, Milch und ein langer Text", "Einmal"]


@pytest.mark.parametrize("title, expected", [
    ("Müll rausbringen", "Müll rausbringen."), ("Zahnarzt!", "Zahnarzt!"), ("🎂 Anna & Tom (30)", "Anna und Tom 30."),
    ("Treffen 18:30", "Treffen 18 Uhr 30."), ("Kino 20:00 Uhr", "Kino 20 Uhr."), ("Dr. Müller - Praxis", "Doktor Müller, Praxis."),
    ("Info https://example.com/x", "Info."), ("[/de] Test", "de Test.")])
def test_titles_for_the_voice(title, expected):
    assert for_the_voice(title) == expected


def test_title_without_words():
    assert for_the_voice("🎉") is None


@pytest.fixture
def answer(monkeypatch):
    """Sets what the calendar answers."""
    monkeypatch.setenv("CALENDAR_URL", "https://example.com/private-secret/basic.ics")

    def _answer(content):
        def get(url, **kwargs):
            if isinstance(content, Exception):
                raise content
            return SimpleNamespace(raise_for_status=lambda: None, content=content.encode())
        monkeypatch.setattr(appointments.requests, "get", get)
    return _answer


def test_says_the_appointments_in_german(answer, spoken):
    answer(calendar(*(["DTSTART;VALUE=DATE:" + date.today().strftime("%Y%m%d"), f"SUMMARY:{title}"] for title in ("Müll", "Zahnarzt"))))
    Appointments().say(slower=1.2)
    assert spoken[0] in [text.format(title="Müll.") for text in replies.FIRST_APPOINTMENT]
    assert spoken[1] in [text.format(title="Zahnarzt.") for text in replies.NEXT_APPOINTMENT] and len(spoken) == 2
    assert set(spoken.speeds) == {1.2}


def test_nothing_today(answer, spoken):
    answer(calendar())
    Appointments().say()
    assert spoken.is_one_of(replies.NO_APPOINTMENTS)


@pytest.mark.parametrize("problem", [requests.ConnectionError("https://example.com/private-secret/basic.ics"), "<html>Sign in"])
def test_the_secret_address_is_not_in_the_log(answer, spoken, capsys, problem):
    answer(problem)
    Appointments().say()
    assert spoken.is_one_of(replies.NO_CALENDAR)
    output = capsys.readouterr()
    assert "Could not get" in output.out + output.err and "secret" not in output.out + output.err


def test_everything_german_is_marked():
    for variant in replies.FIRST_APPOINTMENT + replies.NEXT_APPOINTMENT + replies.NO_APPOINTMENTS + replies.NO_CALENDAR:
        assert variant.startswith("[de]") and variant.endswith(("[/de]", "[/de], Sir."))
