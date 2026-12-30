"""Whether it is dark outside. Calculated from the position of the sun, so it works without internet."""
import math
import os
from datetime import datetime, timezone

DARK_BELOW = 1  # Degrees above the horizon. The sun reaches this about 15 minutes after sunrise


def get_home():
    """Latitude and longitude from the .env file, or None."""
    try:
        return tuple(float(os.environ[name].replace(",", ".")) for name in ("HOME_LATITUDE", "HOME_LONGITUDE"))
    except (KeyError, ValueError):
        return None


def get_sun_height(latitude, longitude, time):
    """In degrees above the horizon, exact to about 0.1 degrees."""
    days = (time - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400
    anomaly = math.radians(357.529 + 0.98560028 * days)
    ecliptic_longitude = math.radians(280.459 + 0.98564736 * days + 1.915 * math.sin(anomaly) + 0.02 * math.sin(2 * anomaly))
    tilt = math.radians(23.439)
    right_ascension = math.atan2(math.cos(tilt) * math.sin(ecliptic_longitude), math.cos(ecliptic_longitude))
    declination = math.asin(math.sin(tilt) * math.sin(ecliptic_longitude))
    hour_angle = math.radians(280.46062 + 360.98564737 * days + longitude) - right_ascension
    latitude = math.radians(latitude)
    return math.degrees(math.asin(math.sin(latitude) * math.sin(declination)
                                  + math.cos(latitude) * math.cos(declination) * math.cos(hour_angle)))


def is_dark():
    """Also true if the home is not known, as light is better than no light."""
    home = get_home()
    return home is None or get_sun_height(*home, datetime.now(timezone.utc)) < DARK_BELOW
