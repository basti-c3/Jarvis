"""Turns down the music of the Spotify player on this machine (pi/setup_spotify.sh) while Jarvis listens and answers."""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

from dotenv import dotenv_values

from shared.paths import ENV_FILE_PATH, SOLOIST_PATH
from shared.utils import Warn

DEFAULT_QUIET_VOLUME = 30  # Percent. The scale is not linear, 10 cannot be heard anymore


def get_quiet_volume():
    """MUSIC_VOLUME_LISTENING of the .env file in percent. Read every time, so a change works without a restart."""
    setting = dotenv_values(ENV_FILE_PATH).get("MUSIC_VOLUME_LISTENING") or DEFAULT_QUIET_VOLUME
    try:
        return max(0, min(100, int(setting)))
    except ValueError:
        Warn(f"MUSIC_VOLUME_LISTENING has to be a number like 30, but is '{setting}'.")
        return DEFAULT_QUIET_VOLUME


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
        self._quiet_volume = None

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
        self._quiet_volume = get_quiet_volume()
        if _find(state, "status") not in ("playing", "buffering") or volume is None or volume <= self._quiet_volume:
            return
        _soloist("volume", str(self._quiet_volume))
        self._normal_volume = volume

    def _turn_up(self):
        if self._normal_volume is None:
            return
        volume, self._normal_volume = self._normal_volume, None
        if _find(json.loads(_soloist("now", "--json")), "volume") == self._quiet_volume:  # Otherwise the user changed it
            _soloist("volume", str(volume))


music_volume = MusicVolume()
