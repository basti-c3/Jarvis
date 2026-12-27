from unittest.mock import patch

import pytest

from jarvis.core.process_command import process_command
from jarvis.spotify.SpotifyService import SpotifyService


class TestProcessingCommand:
    """Tests for verifying song recognition and Spotify command handling."""

    @pytest.mark.parametrize(
        "command, track, artist",
        [
            ("Jarvis, play waka waka from shakira", "waka waka", "shakira"),
            ("play baby one more time", "baby one more time", None),
            ("play hello by toby", "hello", "toby"),
        ]
    )
    def test_play_track_with_artist(self, command, track, artist):
        """Tests that recognized play commands trigger Spotify API call."""
        with patch.object(SpotifyService, "play_track") as mock_play_track:
            process_command(command)
            mock_play_track.assert_called_once_with(track, artist)
