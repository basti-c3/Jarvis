"""Turns down the music of the Spotify player on this machine (pi/setup_spotify.sh) while Jarvis listens and answers."""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

from shared.paths import SOLOIST_PATH
from shared.utils import Warn

QUIET_VOLUME = 10  # Percent


def _soloist(*args):
    return subprocess.run([SOLOIST_PATH, "ctl", *args], capture_output=True, text=True, timeout=5, check=True).stdout


def _find(data, key):
    """The value of a key, wherever it is in the answer of the player."""
    if isinstance(data, dict):
        if key in data:
            return data[key]
        data = list(data.values())
    if isinstance(data, list):
        for value in data:
            found = _find(value, key)
            if found is not None:
                return found
    return None


class MusicVolume:
    def __init__(self):
        # One thread: Jarvis does not have to wait, and turning up never overtakes turning down
        self._worker = ThreadPoolExecutor(max_workers=1)
        self._normal_volume = None  # Only set while the music is turned down

    def turn_down(self):
        self._run(self._turn_down)

    def turn_up(self):
        self._run(self._turn_up)

    def _run(self, action):
        if os.path.exists(SOLOIST_PATH):
            self._worker.submit(self._safely, action)

    @staticmethod
    def _safely(action):
        try:
            action()
        except (subprocess.SubprocessError, OSError, ValueError) as error:
            Warn(f"Could not change the music volume: {getattr(error, 'stderr', '') or error}")

    def _turn_down(self):
        if self._normal_volume is not None:
            return
        state = json.loads(_soloist("now", "--json"))
        volume = _find(state, "volume")
        if _find(state, "status") not in ("playing", "buffering") or volume is None or volume <= QUIET_VOLUME:
            return
        _soloist("volume", str(QUIET_VOLUME))
        self._normal_volume = volume

    def _turn_up(self):
        if self._normal_volume is None:
            return
        volume, self._normal_volume = self._normal_volume, None
        if _find(json.loads(_soloist("now", "--json")), "volume") == QUIET_VOLUME:  # Otherwise the user changed it
            _soloist("volume", str(volume))


music_volume = MusicVolume()
