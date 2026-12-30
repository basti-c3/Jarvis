"""
The report after "good morning" or "report": time, temperature, rain, warnings or tips if they matter, and
your appointments (appointments.py).
The sentences are in jarvis/replies.py. The forecast is from https://open-meteo.com, which is free and needs no account.
"""
import os
from dataclasses import dataclass
from datetime import datetime

import requests

from jarvis import replies
from jarvis.core.appointments import Appointments
from jarvis.core.daylight import get_home
from jarvis.core.report import Report
from jarvis.Jarvis import jarvis
from shared.utils import Warn

URL = "https://api.open-meteo.com/v1/forecast"
CURRENT = ("temperature_2m", "apparent_temperature", "precipitation", "snowfall")
HOURLY = ("temperature_2m", "apparent_temperature", "precipitation_probability", "precipitation", "snowfall",
          "weather_code", "wind_gusts_10m")
DAILY = ("temperature_2m_max", "uv_index_max")
SLOWER = 1.2  # How much longer the sounds are than in short answers
REQUEST_TIMEOUT = (3, 5)  # Seconds to connect / to answer

# When something is worth mentioning
FEELS_DIFFERENT = 4  # Degrees
RAIN_LIKELY = 50  # Percent
RAIN_POSSIBLE = 25
STORM = 60  # Kilometers per hour
SNOW = 1  # Centimeters
HEAT, STRONG_SUN = 30, 6  # Degrees, UV index
THUNDERSTORM_CODES, FREEZING_CODES = {95, 96, 99}, {56, 57, 66, 67}
MAX_WARNINGS = 2


@dataclass
class Weather:
    now: float
    feels: float
    highest: float
    is_falling: bool  # Rain or snow right now
    what: str  # "rain" or "snow"
    chance: int  # The highest one from now on, in percent
    when: str  # The hours with that chance
    outside: float  # How warm it feels during the next hours
    warnings: list


def say_number(value):
    value = round(value)
    return f"minus {-value}" if value < 0 else str(value)


def say_degrees(value):
    return f"{say_number(value)} {'degree' if abs(round(value)) == 1 else 'degrees'}"


def say_time(time):
    hour = time.hour % 12 or 12
    if time.minute == 0:
        return f"{hour} o'clock"
    return f"{hour} {'oh ' if time.minute < 10 else ''}{time.minute}"


def say_hour(hour):
    return "midnight" if hour % 24 == 0 else str(hour % 12 or 12)


def say_when(chances, first_hour):
    """The hours around the highest chance that are nearly as likely."""
    highest = max(chances)
    start = end = chances.index(highest)
    while start > 0 and chances[start - 1] >= 0.7 * highest:
        start -= 1
    while end + 1 < len(chances) and chances[end + 1] >= 0.7 * highest:
        end += 1
    if start == 0 and end == len(chances) - 1:
        return "for the rest of the day"
    if start == 0:
        return f"mostly until {say_hour(first_hour + end + 1)}"
    if start == end:
        return f"mostly around {say_hour(first_hour + start)}"
    return f"mostly between {say_hour(first_hour + start)} and {say_hour(first_hour + end + 1)}"


def read_forecast(forecast):
    """Only looks at the hours from now until midnight: the rain of last night does not matter anymore."""
    current, day = forecast["current"], {name: values[0] for name, values in forecast["daily"].items()}
    now = datetime.fromisoformat(current["time"]).hour
    rest = {name: [value or 0 for value in values[now:]] for name, values in forecast["hourly"].items() if name != "time"}
    snow, water = sum(rest["snowfall"]), sum(rest["precipitation"])  # 1 cm of snow is about 1 mm of water
    is_falling = current["precipitation"] > 0
    chance = max(rest["precipitation_probability"])
    outside = rest["apparent_temperature"][:10]
    wet = sum(value or 0 for value in forecast["hourly"]["precipitation"][:now + 4]) > 0
    codes = set(rest["weather_code"])
    gusts = max(rest["wind_gusts_10m"])
    warnings = [(replies.WARN_THUNDERSTORM, codes & THUNDERSTORM_CODES), (replies.WARN_STORM, gusts >= STORM),
                (replies.WARN_ICE, codes & FREEZING_CODES or (wet and min(rest["temperature_2m"][:4]) <= 0.5)),
                (replies.WARN_SNOW, snow >= SNOW), (replies.WARN_HEAT, day["temperature_2m_max"] >= HEAT),
                (replies.WARN_SUN, now < 16 and (day["uv_index_max"] or 0) >= STRONG_SUN)]
    return Weather(
        now=current["temperature_2m"], feels=current["apparent_temperature"], highest=day["temperature_2m_max"],
        is_falling=is_falling, what="snow" if (current["snowfall"] > 0 if is_falling else snow > 0.7 * water) else "rain",
        chance=round(chance), when=say_when(rest["precipitation_probability"], now), outside=sum(outside) / len(outside),
        warnings=[warning for warning, matters in warnings if matters][:MAX_WARNINGS])


def create_sentences(weather):
    """The variants of each sentence and the values for them."""
    now = say_degrees(weather.now)
    if round(weather.highest) > round(weather.now):
        yield replies.TEMPERATURE, {"now": now, "highest": say_number(weather.highest)}
    else:
        yield replies.TEMPERATURE_HIGHEST, {"now": now}
    if abs(weather.feels - weather.now) >= FEELS_DIFFERENT:
        yield replies.FEELS_LIKE, {"feels": say_degrees(weather.feels)}

    rain = {"what": weather.what, "chance": weather.chance}
    if weather.is_falling:
        yield replies.RAINING, {**rain, "when": weather.when}
    elif weather.chance >= RAIN_POSSIBLE:
        yield replies.RAIN_LATER, {**rain, "when": weather.when}
    else:
        yield replies.STAYS_DRY, rain

    for warning in weather.warnings:
        yield warning, {}
    needs_umbrella = weather.what == "rain" and (weather.is_falling or weather.chance >= RAIN_LIKELY)
    if needs_umbrella and replies.WARN_STORM not in weather.warnings:
        yield replies.TIP_UMBRELLA, {}
    if weather.outside <= 3:
        yield replies.TIP_FREEZING, {}
    elif not needs_umbrella:  # One tip is enough
        if weather.outside <= 11:
            yield replies.TIP_COLD, {}
        elif weather.outside <= 17:
            yield replies.TIP_MILD, {}
        elif weather.outside >= 24 and replies.WARN_HEAT not in weather.warnings:
            yield replies.TIP_WARM, {}


def get_weather():
    home = get_home()
    if home is None:
        raise ValueError("HOME_LATITUDE and HOME_LONGITUDE are missing in the .env file")
    parameters = {"latitude": home[0], "longitude": home[1], "timezone": "auto", "forecast_days": 1,
                  "current": ",".join(CURRENT), "hourly": ",".join(HOURLY), "daily": ",".join(DAILY)}
    for is_last_try in (False, True):
        try:
            response = requests.get(URL, params=parameters, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return read_forecast(response.json())
        except requests.RequestException:
            if is_last_try:
                raise


def get_greeting(hour):
    if 5 <= hour < 12:
        return replies.GOOD_MORNING
    return replies.GOOD_AFTERNOON if 12 <= hour < 18 else replies.GOOD_EVENING


class MorningReport(Report):
    look_up = staticmethod(get_weather)

    def __init__(self):
        super().__init__()
        self._appointments = Appointments() if os.getenv("CALENDAR_URL") else None

    def say(self):
        jarvis.say(replies.TIME, slower=SLOWER, time=say_time(datetime.now()))
        self._say_weather()
        if self._appointments:
            self._appointments.say(slower=SLOWER)

    def _say_weather(self):
        try:
            sentences = list(create_sentences(self._result.result()))
        except Exception as error:  # Anything can be wrong with an answer from the internet
            Warn(f"Could not get the weather: {error}")
            jarvis.say(replies.NO_WEATHER)
            return
        for variants, values in sentences:
            jarvis.say(variants, slower=SLOWER, **values)
