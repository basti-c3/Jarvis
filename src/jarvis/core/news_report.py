"""
The headlines since yesterday: a few from the world and a few from Germany. The sentences around them are in
jarvis/replies.py. For other news, replace the links by those of any other RSS feed.
"""
import re
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

from jarvis import replies
from jarvis.core.german_names import mark_german_names
from jarvis.core.report import Report
from jarvis.Jarvis import jarvis
from shared.utils import Warn

WORLD = "https://feeds.bbci.co.uk/news/world/rss.xml"  # BBC, the most important first
GERMANY = "https://rss.dw.com/rdf/rss-en-ger"  # Deutsche Welle in English
WORLD_HEADLINES, GERMAN_HEADLINES = 4, 2
REQUEST_TIMEOUT = (3, 5)  # Seconds to connect / to answer
MAX_WORDS = 16
SLOWER = 1.5  # How much longer the sounds are than in short answers

# These are not about something that happened
NO_NEWS = re.compile(r"\?|^(how|why|what|who|when|where|watch|listen|in pictures|more than just|quiz|live)\b|\blive updates\b", re.I)
# For the voice
SPOKEN = [
    (r"[\"“”„]|(?<!\w)['‘’]|['‘’](?!\w)", ""),  # Quotes, but not the one in "it's"
    (r"’", "'"),
    (r"\s+[-–—|]\s+", ", "),
    (r"([$£€])(\d[\d.,]*)\s?(m|bn|tn|million|billion|trillion)?\b", lambda match: " ".join(filter(None, (
        match.group(2), {"m": "million", "bn": "billion", "tn": "trillion"}.get(match.group(3), match.group(3)),
        {"$": "dollars", "£": "pounds", "€": "euros"}[match.group(1)])))),
    (r"(\d)\s?bn\b", r"\1 billion"),
    (r"(\d)\s?(km/h|kmh)\b", r"\1 kilometers per hour"),
    (r"(?<=\d),(?=\d{3})", ""),  # The voice would make a pause: "eight, zero"
    (r"(\d)\.(\d)", r"\1 point \2"),
    (r"%", " percent"),
    (r"&", " and "),
]


def read_feed(content, since):
    """The headlines of an RSS feed, in its order."""
    headlines = []
    for item in ElementTree.fromstring(content).iter():
        if item.tag.split("}")[-1] != "item":  # Without the namespace, which only some feeds have
            continue
        values = {child.tag.split("}")[-1]: (child.text or "").strip() for child in item}
        published = (parsedate_to_datetime(values["pubDate"]) if values.get("pubDate")
                     else datetime.fromisoformat(values["date"].replace("Z", "+00:00")))
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published >= since and values.get("title"):
            headlines.append(values["title"])
    return headlines


def get_names(headline):
    """The words with a capital letter. Headlines with the same one are probably about the same story."""
    return {name.lower() for name in re.findall(r"\b[A-Z]\w{3,}", headline)}


def is_same_story(headline, other):
    return any(name.startswith(other_name) or other_name.startswith(name)  # Cuba and Cubans
               for name in get_names(headline) for other_name in get_names(other))


def choose(headlines, number, already_said=()):
    """The first ones, but only one of each story."""
    chosen = []
    for headline in headlines:
        if len(chosen) == number:
            break
        if NO_NEWS.search(headline) or len(headline.split()) > MAX_WORDS:
            continue
        if not any(is_same_story(headline, other) for other in (*already_said, *chosen)):
            chosen.append(headline)
    return chosen


def for_the_voice(headline):
    for pattern, replacement in SPOKEN:
        headline = re.sub(pattern, replacement, headline)
    headline = mark_german_names(" ".join(headline.split()))
    return headline if headline.endswith((".", "!")) else f"{headline}."


def get_headlines():
    """Those of the world and those of Germany. One of them may be missing if its source does not answer."""
    since = datetime.combine(datetime.now().date() - timedelta(days=1), time()).astimezone()

    def get(url):
        try:
            response = requests.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return read_feed(response.content, since)
        except Exception as error:  # Anything can be wrong with an answer from the internet
            Warn(f"Could not get the news from {url}: {error}")
            return []

    with ThreadPoolExecutor(2) as pool:
        world, germany = pool.map(get, (WORLD, GERMANY))
    german = choose(germany, GERMAN_HEADLINES)
    return choose(world, WORLD_HEADLINES, already_said=german), german


class NewsReport(Report):
    look_up = staticmethod(get_headlines)

    def say(self):
        world, german = self._result.result()
        if not world and not german:
            jarvis.say(replies.NO_NEWS)
            return
        for headline in world:
            jarvis.say(for_the_voice(headline), slower=SLOWER)
        if german:
            jarvis.say(replies.NEWS_GERMANY, slower=SLOWER)
        for headline in german:
            jarvis.say(for_the_voice(headline), slower=SLOWER)
