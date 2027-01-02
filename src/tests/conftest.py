"""Keeps every test away from the real lights, the Spotify account and the speakers."""
import os

# Set before any jarvis module is imported. load_dotenv() does not override existing variables.
os.environ.update({
    "HOME_LATITUDE": "52.52",  # Berlin
    "HOME_LONGITUDE": "13.41",
    "PHONE_NAME": "",
    "CALENDAR_URL": "",
    "MQTT_BROKER": "127.0.0.1",
    "MQTT_PORT": "1",  # Nothing listens here
    "MQTT_USER": "test",
    "MQTT_PASSWORD": "test",
    "SPOTIFY_CLIENT_ID": "test",
    "SPOTIFY_CLIENT_SECRET": "test",
    "SPOTIFY_REFRESH_TOKEN": "test",
})

import pytest
import requests

import jarvis.Jarvis
import jarvis.core.clap_samples
import jarvis.spotify.SpotifyApiCommunicationService as spotify_api_module
from tts_service.utils import SLOWER


class Spoken(list):
    def __init__(self):
        super().__init__()
        self.speeds = []  # How much slower each of them was said

    def add(self, text):
        signal = SLOWER.match(text)
        self.speeds.append(float(signal.group(1)) if signal else 1)
        self.append(text[signal.end():] if signal else text)

    def is_one_of(self, variants, **values):
        """Whether exactly one thing was said, which is one of the variants."""
        return len(self) == 1 and self[0] in [variant.format(**values) for variant in variants]


@pytest.fixture(autouse=True)
def spoken(monkeypatch):
    """Collects everything Jarvis says instead of playing it."""
    texts = Spoken()
    monkeypatch.setattr(jarvis.Jarvis, "send_tts_service", texts.add)
    return texts


@pytest.fixture(autouse=True)
def clap_folder(monkeypatch, tmp_path):
    """No test saves anything in the real folder."""
    monkeypatch.setattr(jarvis.core.clap_samples, "FOLDER", tmp_path / "clap_samples")
    return tmp_path / "clap_samples"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(self, method, url, **kwargs):
        raise AssertionError(f"Test tried to access the network: {method} {url}")

    monkeypatch.setattr(requests.Session, "request", refuse)


@pytest.fixture(autouse=True)
def no_real_env_file(monkeypatch, tmp_path):
    """The real .env contains the Spotify login, which Jarvis reads and can also replace."""
    monkeypatch.setattr(spotify_api_module, "ENV_FILE_PATH", str(tmp_path / "missing.env"))
