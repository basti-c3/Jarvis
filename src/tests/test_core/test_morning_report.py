from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
import requests

from jarvis import replies
from jarvis.core import daylight, morning_report
from jarvis.core.morning_report import MorningReport, create_sentences, get_greeting, read_forecast, say_degrees, say_time, say_when


@pytest.mark.parametrize("time, expected", [
    # Sunrise and sunset in Berlin according to the weather service: 8:17 and 16:00 (one hour later than UTC)
    ("2026-12-30 07:17", -0.8), ("2026-12-30 15:00", -0.8),
    ("2026-06-21 11:08", 60.9),  # Noon in summer: 90 - 52.52 + 23.44
])
def test_height_of_the_sun(time, expected):
    time = datetime.fromisoformat(time).replace(tzinfo=timezone.utc)
    assert daylight.get_sun_height(52.52, 13.41, time) == pytest.approx(expected, abs=0.3)


@pytest.mark.parametrize("time, dark", [("06:00", True), ("07:20", True), ("07:45", False), ("12:00", False),
                                        ("15:30", True), ("23:00", True)])
def test_dark(monkeypatch, time, dark):
    now = datetime.fromisoformat(f"2026-12-30 {time}").replace(tzinfo=timezone.utc)
    monkeypatch.setattr(daylight, "datetime", type("Now", (datetime,), {"now": classmethod(lambda cls, zone: now)}))
    assert daylight.is_dark() == dark


@pytest.mark.parametrize("value", [None, "", "here"])
def test_light_is_turned_on_if_the_home_is_not_known(monkeypatch, value):
    monkeypatch.delenv("HOME_LATITUDE") if value is None else monkeypatch.setenv("HOME_LATITUDE", value)
    assert daylight.is_dark()


@pytest.mark.parametrize("hour, minute, expected", [(7, 40, "7 40"), (8, 5, "8 oh 5"), (8, 0, "8 o'clock"),
                                                    (0, 30, "12 30"), (13, 15, "1 15")])
def test_time(hour, minute, expected):
    assert say_time(datetime(2026, 1, 1, hour, minute)) == expected


@pytest.mark.parametrize("hour, expected", [
    (5, replies.GOOD_MORNING), (11, replies.GOOD_MORNING), (12, replies.GOOD_AFTERNOON), (17, replies.GOOD_AFTERNOON),
    (18, replies.GOOD_EVENING), (23, replies.GOOD_EVENING), (2, replies.GOOD_EVENING)])
def test_greeting(hour, expected):
    assert get_greeting(hour) == expected


@pytest.mark.parametrize("value, expected", [(3.4, "3 degrees"), (1.2, "1 degree"), (-0.4, "0 degrees"),
                                             (-1.1, "minus 1 degree"), (-5, "minus 5 degrees")])
def test_degrees(value, expected):
    assert say_degrees(value) == expected


@pytest.mark.parametrize("chances, expected", [
    ([0, 0, 70, 60, 80, 10], "mostly between 9 and 12"),
    ([0, 0, 0, 0, 0, 70, 0], "mostly around 12"),
    ([90, 80, 0, 0], "mostly until 9"),
    ([50, 50, 50], "for the rest of the day"),
    ([0, 0, 0, 0, 0, 0, 40, 40], "mostly between 1 and 3"),
])
def test_when_it_rains(chances, expected):
    assert say_when(chances, first_hour=7) == expected


def forecast(hour=7, now=9, highest=15, feels=None, falling=0, snowfall=0, uv=2, **hourly):
    values = {"temperature_2m": now, "apparent_temperature": now, "precipitation_probability": 5, "precipitation": 0,
              "snowfall": 0, "weather_code": 3, "wind_gusts_10m": 20, **hourly}
    return {
        "current": {"time": f"2026-12-30T{hour:02}:15", "temperature_2m": now, "precipitation": falling,
                    "apparent_temperature": now if feels is None else feels, "snowfall": snowfall},
        "hourly": {"time": [], **{name: value if isinstance(value, list) else [value] * 24 for name, value in values.items()}},
        "daily": {"time": ["2026-12-30"], "temperature_2m_max": [highest], "uv_index_max": [uv]},
    }


def report(**values):
    return [variants for variants, _ in create_sentences(read_forecast(forecast(**values)))]


@pytest.mark.parametrize("values, expected", [
    ({}, [replies.TEMPERATURE, replies.STAYS_DRY, replies.TIP_COLD]),
    ({"now": 14, "highest": 14}, [replies.TEMPERATURE_HIGHEST, replies.STAYS_DRY, replies.TIP_MILD]),
    ({"now": 20, "highest": 22}, [replies.TEMPERATURE, replies.STAYS_DRY]),
    ({"now": 25, "highest": 28}, [replies.TEMPERATURE, replies.STAYS_DRY, replies.TIP_WARM]),
    ({"now": 25, "highest": 34, "uv": 8}, [replies.TEMPERATURE, replies.STAYS_DRY, replies.WARN_HEAT, replies.WARN_SUN]),
    ({"feels": 4}, [replies.TEMPERATURE, replies.FEELS_LIKE, replies.STAYS_DRY, replies.TIP_COLD]),
    ({"precipitation_probability": 30}, [replies.TEMPERATURE, replies.RAIN_LATER, replies.TIP_COLD]),
    ({"precipitation_probability": 80}, [replies.TEMPERATURE, replies.RAIN_LATER, replies.TIP_UMBRELLA]),
    ({"falling": 0.3, "precipitation_probability": 80}, [replies.TEMPERATURE, replies.RAINING, replies.TIP_UMBRELLA]),
    ({"precipitation_probability": 80, "wind_gusts_10m": 75}, [replies.TEMPERATURE, replies.RAIN_LATER, replies.WARN_STORM]),
    ({"weather_code": 95, "precipitation_probability": 60},
     [replies.TEMPERATURE, replies.RAIN_LATER, replies.WARN_THUNDERSTORM, replies.TIP_UMBRELLA]),
    ({"now": -2, "highest": 1, "falling": 0.3, "snowfall": 0.2, "precipitation": 0.3,
      "precipitation_probability": 90}, [replies.TEMPERATURE, replies.RAINING, replies.WARN_ICE, replies.TIP_FREEZING]),
])
def test_report(values, expected):
    assert report(**values) == expected


def test_rain_of_last_night_does_not_matter():
    chances = [100] * 7 + [10] * 17
    weather = read_forecast(forecast(precipitation_probability=chances))
    assert weather.chance == 10


def test_snow_instead_of_rain():
    weather = read_forecast(forecast(now=-1, highest=0, precipitation=0.5, precipitation_probability=80) |
                            {"current": {"time": "2026-12-30T07:15", "temperature_2m": -1, "apparent_temperature": -4,
                                         "precipitation": 0.5, "snowfall": 0.4}})
    assert weather.what == "snow"


@pytest.fixture
def answers(monkeypatch):
    """What the weather service answers, one after the other."""
    answers = []

    def get(url, **kwargs):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: answer)

    monkeypatch.setattr(morning_report.requests, "get", get)
    return answers


def test_says_everything(answers, spoken):
    answers += [requests.ConnectionError("one hiccup"), forecast(precipitation_probability=80)]
    MorningReport().say()
    assert len(spoken) == 4  # Time, temperature, rain, umbrella
    assert "80" in spoken[2]
    assert not any("{" in sentence for sentence in spoken)
    assert set(spoken.speeds) == {1.2}


def test_appointments_come_last_even_without_weather(answers, spoken, monkeypatch):
    answers += [requests.ConnectionError("offline")] * 2
    monkeypatch.setenv("CALENDAR_URL", "https://example.com/private/basic.ics")
    monkeypatch.setattr(morning_report, "Appointments",
                        lambda: SimpleNamespace(say=lambda slower: morning_report.jarvis.say("Zahnarzt.", slower=slower)))
    MorningReport().say()
    assert len(spoken) == 3 and spoken[1] in replies.NO_WEATHER and spoken[2] == "Zahnarzt."
    assert spoken.speeds[-1] == 1.2


@pytest.mark.parametrize("problem", [[requests.ConnectionError("offline")] * 2, [{"error": True}]])
def test_says_if_there_is_no_weather(answers, spoken, problem):
    answers += problem
    MorningReport().say()
    assert len(spoken) == 2 and spoken[1] in replies.NO_WEATHER


def test_no_home_no_weather(monkeypatch, spoken):
    monkeypatch.delenv("HOME_LATITUDE")
    MorningReport().say()
    assert len(spoken) == 2 and spoken[1] in replies.NO_WEATHER
