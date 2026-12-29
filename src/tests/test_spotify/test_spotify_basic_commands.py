from unittest.mock import patch

import pytest

from jarvis.core.process_command import process_command
from jarvis.exceptions import SpotifyConnectionError
from jarvis.spotify.SpotifyApiCommunicationService import SpotifyApiCommunicationService


class TestSpotifyBasicCommand:
    """Pytest-style tests for SpotifyCommand basic commands."""

    @pytest.mark.parametrize(
        "command, method, arguments",
        [
            ("Jarvis, stop playing music", "stop", ()),
            ("Jarvis, skip this song, please", "skip", ()),
            ("play", "play", ()),
            ("pause", "stop", ()),
            ("pause the music", "stop", ()),
            ("pass", "stop", ()),
            ("past the music", "stop", ()),
            ("poses a music", "stop", ()),
            ("resume", "play", ()),
            ("resume playing", "play", ()),
            ("continue", "play", ()),
            ("repeat this song", "repeat_mode", (True,)),
            ("turn repeat off", "repeat_mode", (False,)),
            ("turn off repeat", "repeat_mode", (False,)),
        ]
    )
    def test_basic_command(self, command, method, arguments):
        with patch.object(SpotifyApiCommunicationService, method) as mock_method:
            process_command(command)
            mock_method.assert_called_once_with(*arguments)


class TestDeviceSelection:
    def select(self, devices):
        api = SpotifyApiCommunicationService()
        with patch.object(api, "get_available_devices", return_value=devices):
            api._ensure_device_connected()
        return api.device_id

    def test_active_device_is_preferred(self):
        assert self.select([{"id": "a", "is_active": False}, {"id": "b", "is_active": True}]) == "b"

    def test_first_device_without_active_one(self):
        assert self.select([{"id": None}, {"id": "a", "is_active": False}]) == "a"

    @pytest.mark.parametrize("devices", [None, []])
    def test_no_device(self, devices):
        with pytest.raises(SpotifyConnectionError):
            self.select(devices)
