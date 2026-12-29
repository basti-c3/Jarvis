from types import SimpleNamespace

import pytest

import jarvis.spotify.SpotifyService as module
from jarvis import replies
from jarvis.exceptions import SpotifyConnectionError
from jarvis.spotify.ResponseError import ResponseError
from jarvis.spotify.SpotifyApiCommunicationService import PlaybackNotStartedError
from jarvis.spotify.SpotifyService import spotify_service


@pytest.mark.parametrize("link, uri", [
    ("https://open.spotify.com/playlist/5aFhzstqyUPMzW733NVvlG", "spotify:playlist:5aFhzstqyUPMzW733NVvlG"),
    ("https://open.spotify.com/intl-de/artist/abc?si=123", "spotify:artist:abc"),
])
def test_plays_the_link_silently(monkeypatch, spoken, link, uri):
    calls = []
    monkeypatch.setattr(module, "get_spotify_api", lambda: SimpleNamespace(
        play_context=lambda context_uri, shuffle: calls.append((context_uri, shuffle))))
    spotify_service.play_link(link)
    assert calls == [(uri, True)] and spoken == []


def test_says_if_nothing_plays(monkeypatch, spoken):
    def play_context(context_uri, shuffle):
        raise PlaybackNotStartedError("nothing")

    monkeypatch.setattr(module, "get_spotify_api", lambda: SimpleNamespace(play_context=play_context))
    spotify_service.play_link("https://open.spotify.com/playlist/abc")
    assert spoken.is_one_of(replies.PLAY_FAILED)


@pytest.mark.parametrize("error", [None, ResponseError(SimpleNamespace(status_code=403)), ConnectionError("offline"),
                                   SpotifyConnectionError("no player")])
def test_pauses_silently(monkeypatch, spoken, error):
    calls = []

    def stop():
        calls.append("stop")
        if error:
            raise error

    monkeypatch.setattr(module, "get_spotify_api", lambda: SimpleNamespace(stop=stop))
    spotify_service.pause_silently()
    assert calls == ["stop"] and spoken == []
