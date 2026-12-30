"""
Volume of the Spotify player on this machine (pi/setup_spotify.sh). The music is turned down while Jarvis listens or
speaks, and can be changed with a command. The volume of Jarvis himself is JARVIS_VOLUME in the .env file.
"""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from dotenv import dotenv_values

from shared.paths import ENV_FILE_PATH, SOLOIST_PATH
from shared.utils import Warn

DEFAULT_QUIET_VOLUME = 40  # Percent of the current volume


def get_quiet_volume():
    """MUSIC_VOLUME_LISTENING of the .env file in percent. Read every time, so a change works without a restart."""
    setting = dotenv_values(ENV_FILE_PATH).get("MUSIC_VOLUME_LISTENING") or DEFAULT_QUIET_VOLUME
    try:
        return max(0, min(100, int(setting)))
    except ValueError:
        Warn(f"MUSIC_VOLUME_LISTENING has to be a number like {DEFAULT_QUIET_VOLUME}, but is '{setting}'.")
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
        self._reasons = 0  # How many times it was turned down and not up again. He also speaks during a command

    @contextmanager
    def quiet(self):
        self.turn_down()
        try:
            yield
        finally:
            self.turn_up()

    def turn_down(self):
        """Has to be followed by turn_up(). Can be repeated, as Jarvis also speaks during a command."""
        self._run(self._turn_down)

    def turn_up(self):
        self._run(self._turn_up)

    def change(self, get_new_volume):
        """
        Waits until it is done. While the music is turned down, the new volume is used as soon as it is turned up again.
        :param get_new_volume: Gets the normal volume in percent and returns the new one
        :return: The new volume, or None if it could not be changed
        """
        if not os.path.exists(SOLOIST_PATH):
            return None
        return self._worker.submit(self._safely, lambda: self._change(get_new_volume)).result()

    def _run(self, action):
        if os.path.exists(SOLOIST_PATH):
            self._worker.submit(self._safely, action)

    @staticmethod
    def _safely(action):
        try:
            return action()
        except (subprocess.SubprocessError, OSError, ValueError) as error:
            Warn(f"Could not change the music volume: {getattr(error, 'stderr', '') or error}")

    def _change(self, get_new_volume):
        volume = _find(json.loads(_soloist("now", "--json")), "volume")
        if volume is None:
            raise ValueError("The player did not say its volume")
        is_turned_down = self._normal_volume is not None and volume == self._quiet_volume
        new_volume = max(0, min(100, round(get_new_volume(self._normal_volume if is_turned_down else volume))))
        if is_turned_down:
            self._normal_volume = new_volume
        else:
            _soloist("volume", str(new_volume))
            self._normal_volume = None
        return new_volume

    def _turn_down(self):
        """Also if nothing is playing, so that music that is started by the command is quiet from the beginning."""
        self._reasons += 1
        volume = _find(json.loads(_soloist("now", "--json")), "volume")
        if not volume or self._normal_volume not in (None, volume):  # The same as before if the player has reset it
            return
        self._quiet_volume = round(volume * get_quiet_volume() / 100)
        _soloist("volume", str(self._quiet_volume))
        self._normal_volume = volume

    def _turn_up(self):
        self._reasons = max(0, self._reasons - 1)
        if self._reasons:
            return
        if self._normal_volume is None:
            return
        volume, self._normal_volume = self._normal_volume, None
        if _find(json.loads(_soloist("now", "--json")), "volume") == self._quiet_volume:  # Otherwise the user changed it
            _soloist("volume", str(volume))


music_volume = MusicVolume()
