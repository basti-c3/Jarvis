import http.client
import json
import socket
import threading
from urllib.parse import parse_qs, urlparse

import pytest
import requests

import jarvis.spotify.SpotifyApiCommunicationService as api_module
import jarvis.spotify.get_refresh_token_from_authorization as login
from jarvis.core.process_command import process_command
from jarvis.spotify.SpotifyApiCommunicationService import SpotifyApiCommunicationService, SpotifyLoginRequiredError


class FakeSpotify:
    """Answers the requests of Jarvis like Spotify and stores them."""

    def __init__(self):
        self.requests = []
        self.token_answer = (200, {"access_token": "access", "expires_in": 3600})
        self.play_answer = (204, None)
        self.devices = [{"id": "device", "name": "Speaker", "type": "Speaker", "is_active": True}]
        self.tracks = [{"uri": f"spotify:track:{number}", "name": name, "artists": [{"name": "Adele", "id": "adele"}]}
                       for number, name in enumerate(["Hello", "Skyfall", "hello", "Skyfall", "Easy on Me"])]
        self.player = {"is_playing": True, "progress_ms": 500, "device": {"id": "device", "name": "Speaker"}}

    def request(self, session, method, url, **kwargs):
        path = urlparse(url).path
        self.requests.append((method.upper(), path, parse_qs(urlparse(url).query), kwargs))
        offset = (kwargs.get("params") or {}).get("offset", 0)  # Like Spotify, return only a few songs at once
        status, body = {
            "/api/token": self.token_answer,
            "/v1/me/player/devices": (200, {"devices": self.devices}),
            "/v1/me/player": (200, self.player),
            "/v1/search": (200, {"artists": {"items": [{"id": "artist_id"}]},
                                 "playlists": {"items": [None, {"id": "playlist_id"}]},
                                 "tracks": {"items": self.tracks[offset:offset + 3]}}),
            "/v1/me/player/shuffle": (204, None),
            "/v1/me/player/play": self.play_answer,
        }[path]  # A KeyError means that Jarvis uses an endpoint that is not expected
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(body).encode() if body is not None else b""
        return response

    def sent_to(self, path):
        return [request for request in self.requests if request[1] == path]


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("# comment\nSPOTIFY_REFRESH_TOKEN=old\nMQTT_USER=me\n")
    monkeypatch.setattr(api_module, "ENV_FILE_PATH", str(path))
    monkeypatch.setattr(login, "ENV_FILE_PATH", str(path))
    return path


@pytest.fixture
def spotify(monkeypatch, tmp_path, env_file):
    fake = FakeSpotify()
    monkeypatch.setattr(requests.Session, "request", lambda session, method, url, **kw:
                        fake.request(session, method, url, **kw))
    monkeypatch.setattr(api_module, "SPOTIFY_TOKEN_DIR_PATH", str(tmp_path / "tokens"))
    (tmp_path / "tokens").mkdir()
    monkeypatch.setattr(api_module, "_spotify_api", None)
    monkeypatch.setattr(api_module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(api_module, "START_TIMEOUT", 0)
    monkeypatch.setattr(api_module, "TRACKS_PER_SEARCH", 3)
    monkeypatch.delenv("SPOTIFY_DEVICE", raising=False)
    return fake


@pytest.mark.parametrize(
    "command, context_uri, answer",
    [
        ("play something from adele", "spotify:artist:artist_id", "Playing music by adele."),
        ("play playlist rock music", "spotify:playlist:playlist_id", "Playing the playlist rock music."),
        ("play some chilling music", "spotify:playlist:playlist_id", "Playing the playlist chilling."),
    ]
)
def test_artist_and_playlist_are_played_as_context(spotify, spoken, command, context_uri, answer):
    process_command(command)
    (_, _, query, kwargs), = spotify.sent_to("/v1/me/player/play")
    assert kwargs["json"] == {"context_uri": context_uri}
    assert query == {"device_id": ["device"]}
    assert spoken == [f"Certainly, Sir. {answer}"]


def test_refused_playback_is_reported(spotify, spoken):
    spotify.play_answer = (403, {"error": {"status": 403, "message": "Premium required"}})
    process_command("play something from adele")
    assert len(spoken) == 1
    assert "I encountered a problem" in spoken[0]


def test_replaced_refresh_token_is_stored(spotify, env_file, tmp_path):
    spotify.token_answer = (200, {"access_token": "access", "expires_in": 3600, "refresh_token": "new"})
    api = SpotifyApiCommunicationService()
    assert api.get_access_token() == "access"
    assert api.refresh_token == "new"
    content = env_file.read_text()
    assert "new" in content and "old" not in content
    assert "# comment" in content and "MQTT_USER=me" in content
    token_file, = (tmp_path / "tokens").iterdir()
    assert "refresh_token" not in token_file.read_text()


def test_expired_login_tells_what_to_do(spotify):
    spotify.token_answer = (400, {"error": "invalid_grant"})
    with pytest.raises(SpotifyLoginRequiredError, match="spotify_login.bat"):
        SpotifyApiCommunicationService().get_access_token()


def test_login_stores_the_refresh_token(spotify, env_file):
    spotify.token_answer = (200, {"access_token": "access", "refresh_token": "new"})
    assert login.get_refresh_token_from_authorization("code")
    assert spotify.requests[0][3]["data"]["redirect_uri"] == "http://127.0.0.1:3000/callback"
    assert "new" in env_file.read_text()


@pytest.mark.parametrize("user_input", ["ABC", " http://127.0.0.1:3000/callback?code=ABC&state=x \n"])
def test_authorization_code_is_extracted(user_input):
    assert login.extract_authorization_code(user_input) == "ABC"


def test_denied_login():
    with pytest.raises(ValueError, match="access_denied"):
        login.extract_authorization_code("http://127.0.0.1:3000/callback?error=access_denied")


def test_pasting_the_wrong_link_is_explained():
    with pytest.raises(ValueError, match="after you accepted"):
        login.extract_authorization_code("https://accounts.spotify.com/authorize?client_id=x")


def test_redirect_of_the_browser_is_caught(monkeypatch):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    monkeypatch.setattr(login, "spotify_redirect_url", f"http://127.0.0.1:{port}/callback")

    def browse():
        for path in ("/favicon.ico", "/callback?code=ABC"):
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            connection.request("GET", path)
            connection.getresponse().read()

    answer = login.wait_for_redirect(on_ready=lambda: threading.Thread(target=browse, daemon=True).start())
    assert login.extract_authorization_code(answer) == "ABC"


def test_new_login_is_used_without_restart(spotify, env_file):
    api = SpotifyApiCommunicationService()
    spotify.token_answer = (400, {"error": "invalid_grant"})
    with pytest.raises(SpotifyLoginRequiredError):
        api.get_access_token()
    env_file.write_text("SPOTIFY_REFRESH_TOKEN='fresh'\n")
    spotify.token_answer = (200, {"access_token": "access", "expires_in": 3600})
    assert api.get_access_token() == "access"
    assert spotify.requests[-1][3]["data"]["refresh_token"] == "fresh"


PI = {"id": "pi", "name": "Jarvis", "type": "Speaker", "is_active": False}


def test_music_that_does_not_start_is_reported(spotify, spoken):
    spotify.player["is_playing"] = False
    process_command("play something from adele")
    assert spoken == ["I apologize, but something went wrong when trying to play something from Spotify."]


def test_configured_device_is_preferred_over_the_active_one(spotify, spoken, monkeypatch):
    monkeypatch.setenv("SPOTIFY_DEVICE", "jarvis")
    spotify.devices.append(PI)
    spotify.player["device"] = PI
    process_command("play something from adele")
    assert spotify.sent_to("/v1/me/player/play")[0][2] == {"device_id": ["pi"]}
    assert spoken == ["Certainly, Sir. Playing music by adele."]


def test_never_plays_elsewhere_if_the_configured_device_is_missing(spotify, monkeypatch, tmp_path):
    monkeypatch.setenv("SPOTIFY_DEVICE", "Jarvis")
    monkeypatch.setattr(api_module, "SOLOIST_PATH", str(tmp_path / "missing"))
    with pytest.raises(api_module.SpotifyConnectionError, match="Jarvis"):
        process_command("play something from adele")
    assert not spotify.sent_to("/v1/me/player/play")


def test_own_player_is_woken_up_if_spotify_forgot_it(spotify, monkeypatch, tmp_path):
    (tmp_path / "soloist").touch()
    monkeypatch.setenv("SPOTIFY_DEVICE", "Jarvis")
    monkeypatch.setattr(api_module, "SOLOIST_PATH", str(tmp_path / "soloist"))
    monkeypatch.setattr(api_module.subprocess, "run", lambda command, **kwargs: spotify.devices.append(PI))
    spotify.player["device"] = PI
    process_command("play something from adele")
    assert spotify.sent_to("/v1/me/player/play")[0][2] == {"device_id": ["pi"]}


def played(spotify):
    return spotify.sent_to("/v1/me/player/play")[0][3]["json"]


def test_song_is_followed_by_others_of_the_artist(spotify, spoken):
    process_command("play hello by adele")
    assert played(spotify) == {"uris": ["spotify:track:0", "spotify:track:1", "spotify:track:4"],
                               "offset": {"position": 0}}
    assert spotify.sent_to("/v1/me/player/shuffle")[0][2]["state"] == ["false"]
    assert spoken == ["Certainly, Sir. Playing Hello by Adele."]


def test_song_that_cannot_be_pronounced_is_played(spotify, spoken):
    spotify.tracks[0]["name"] = "夜に駆ける"
    process_command("play hello by adele")
    assert played(spotify)["uris"][0] == "spotify:track:0"
    assert spoken == ["Certainly, Sir. Playing your song."]


def test_missing_song_is_named(spotify, spoken):
    spotify.tracks = []
    process_command("play hello by adele")
    assert spoken == ["Sorry Sir, but I could not find the song hello by adele."]


def test_songs_of_similar_artists_are_not_queued(spotify):
    spotify.tracks[1]["artists"] = [{"name": "Adela", "id": "adela"}]
    spotify.tracks[3]["artists"] = [{"name": "Adela", "id": "adela"}]
    process_command("play hello by adele")
    assert played(spotify)["uris"] == ["spotify:track:0", "spotify:track:4"]


def test_song_is_played_even_without_others(spotify, spoken):
    spotify.tracks = spotify.tracks[:1]
    process_command("play hello")
    assert played(spotify)["uris"] == ["spotify:track:0"]


def test_playlist_is_shuffled(spotify):
    process_command("play some chilling music")
    assert spotify.sent_to("/v1/me/player/shuffle")[0][2]["state"] == ["true"]


@pytest.mark.parametrize("failures, start_timeout", [(1, 60), (1000, -1)])
def test_lost_connection_after_the_start_is_no_error(spotify, spoken, monkeypatch, failures, start_timeout):
    """The music already plays then. A short dropout is tried again, a long one is ignored."""
    monkeypatch.setattr(api_module, "START_TIMEOUT", start_timeout)
    checks = []

    def request(session, method, url, **kwargs):
        if urlparse(url).path == "/v1/me/player":
            checks.append(url)
            if len(checks) <= failures:
                raise requests.exceptions.ReadTimeout("no answer")
        return spotify.request(session, method, url, **kwargs)

    monkeypatch.setattr(requests.Session, "request", request)
    process_command("play something from adele")
    assert len(spoken) == 1 and "Playing music by" in spoken[0]
    assert len(checks) == (2 if failures == 1 else 1)


def test_connection_is_kept_only_during_a_command(spotify, monkeypatch):
    now = [100.0]
    monkeypatch.setattr(api_module.time, "monotonic", lambda: now[0])
    api = SpotifyApiCommunicationService()
    first = api._http
    now[0] += 5
    assert api._http is first
    now[0] += api_module.CONNECTION_REUSE_SECONDS + 1
    assert api._http is not first


def test_one_failed_search_keeps_the_other_songs(spotify, monkeypatch):
    def request(session, method, url, **kwargs):
        if (kwargs.get("params") or {}).get("offset"):
            raise requests.exceptions.ReadTimeout("no answer")
        return spotify.request(session, method, url, **kwargs)

    monkeypatch.setattr(requests.Session, "request", request)
    songs = SpotifyApiCommunicationService().get_more_tracks({"name": "Other", "artists": [{"name": "Adele", "id": "adele"}]})
    assert songs == ["spotify:track:0", "spotify:track:1"]


def test_prepared_command_does_not_search_the_device_again(spotify):
    from jarvis.spotify.SpotifyService import SpotifyService
    service = SpotifyService()
    assert not service.is_prepared()
    service.prepare()
    assert service.is_prepared()
    service.play_artist("adele")
    assert len(spotify.sent_to("/v1/me/player/devices")) == 1


def test_failed_preparation_is_silent(spotify, spoken):
    from jarvis.spotify.SpotifyService import SpotifyService
    spotify.devices = []
    SpotifyService().prepare()
    assert spoken == []
