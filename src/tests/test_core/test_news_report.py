from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace

import pytest
import requests

from jarvis import replies
from jarvis.core import news_report
from jarvis.core.news_report import NewsReport, choose, for_the_voice, read_feed

NOW = datetime.now(timezone.utc)


def feed(*headlines, hours_ago=0):
    date = format_datetime(NOW - timedelta(hours=hours_ago))
    items = "".join(f"<item><title>{headline}</title><pubDate>{date}</pubDate></item>" for headline in headlines)
    return f'<rss><channel><title>Name of the feed</title>{items}</channel></rss>'.encode()


def test_reads_both_kinds_of_feeds():
    since = datetime(2026, 12, 29, tzinfo=timezone.utc)
    rdf = b'''<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:dc="http://purl.org/dc/elements/1.1/"
        xmlns="http://purl.org/rss/1.0/"><item><title>New</title><dc:date>2026-12-30T08:00:00Z</dc:date></item>
        <item><title>Old</title><dc:date>2026-12-28T08:00:00Z</dc:date></item></rdf:RDF>'''
    assert read_feed(rdf, since) == ["New"]
    assert read_feed(feed("One", "Two"), NOW - timedelta(days=1)) == ["One", "Two"]
    assert read_feed(feed("One", hours_ago=50), NOW - timedelta(days=1)) == []


def test_only_one_headline_of_each_story():
    headlines = ["Storm hits Portugal", "Portuguese ask for help", "Portugal counts the damage", "Bridge opens in Norway"]
    assert choose(headlines, 3) == ["Storm hits Portugal", "Portuguese ask for help", "Bridge opens in Norway"]
    assert choose(headlines, 3, already_said=["Norway wins"]) == ["Storm hits Portugal", "Portuguese ask for help"]
    assert choose(headlines, 1) == ["Storm hits Portugal"]


@pytest.mark.parametrize("headline", ["Is this the end?", "How bridges are built", "Watch: a bridge opens",
                                      "Bridge opens - live updates", "word " * 17])
def test_what_is_not_news(headline):
    assert choose([headline], 1) == []


@pytest.mark.parametrize("headline, expected", [
    ("US and UK sign 'historic' deal", "US and UK sign historic deal."),
    ("It's the king’s “last” speech", "It's the king's last speech."),
    ("8,000 homes without power", "8000 homes without power."),
    ("Bridge costs $2.5bn", "Bridge costs 2 point 5 billion dollars."),
    ("Fine of €30m for airline", "Fine of 30 million euros for airline."),
    ("Prices rise 3.1% – more to come", "Prices rise 3 point 1 percent, more to come."),
    ("Jets of 35-year-old crash", "Jets of 35-year-old crash."),
    ("Fire in Würzburg", "Fire in [de]Würzburg[/de]."),
    ("Leverkusen’s mayor on Merz's visit", "[de]Lewerkuhsens[/de] mayor on [de]Merz[/de] visit."),
    ("Berliners celebrate", "Berliners celebrate."),
    ("R&D budget cut!", "R and D budget cut!"),
])
def test_headlines_for_the_voice(headline, expected):
    assert for_the_voice(headline) == expected


@pytest.fixture
def feeds(monkeypatch):
    """What the sources answer."""
    feeds = {news_report.WORLD: feed("Storm hits Portugal", "Bridge opens in Norway"),
             news_report.GERMANY: feed("Airport opens near Hanover")}

    def get(url, **kwargs):
        if isinstance(feeds[url], Exception):
            raise feeds[url]
        return SimpleNamespace(raise_for_status=lambda: None, content=feeds[url])

    monkeypatch.setattr(news_report.requests, "get", get)
    return feeds


def test_says_the_news(feeds, spoken):
    NewsReport().say()
    assert spoken[:2] == ["Storm hits Portugal.", "Bridge opens in Norway."]
    assert spoken[2] in replies.NEWS_GERMANY
    assert spoken[3:] == ["Airport opens near Hanover."]
    assert set(spoken.speeds) == {news_report.SLOWER}


def test_one_source_is_missing(feeds, spoken):
    feeds[news_report.GERMANY] = requests.ConnectionError("offline")
    NewsReport().say()
    assert spoken == ["Storm hits Portugal.", "Bridge opens in Norway."]


@pytest.mark.parametrize("answer", [requests.ConnectionError("offline"), b"<html>Sorry", feed()])
def test_no_news(feeds, spoken, answer):
    feeds[news_report.WORLD] = feeds[news_report.GERMANY] = answer
    NewsReport().say()
    assert spoken.is_one_of(replies.NO_NEWS)
