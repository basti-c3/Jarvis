"""
Turns down the music that plays on this machine (pi/setup_spotify.sh) while Jarvis listens and answers.

Changes the volume of the music stream in PipeWire. The volume of the Spotify player itself can be the one of the whole
speaker, so that Jarvis would become quiet as well.
"""
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from dotenv import dotenv_values

from shared.paths import ENV_FILE_PATH
from shared.speaker import get_pipewire_nodes
from shared.utils import Warn

DEFAULT_QUIET_VOLUME = 40  # Percent of the normal volume. The scale is not linear, 10 cannot be heard anymore


def get_quiet_volume():
    """MUSIC_VOLUME_LISTENING of the .env file in percent. Read every time, so a change works without a restart."""
    setting = dotenv_values(ENV_FILE_PATH).get("MUSIC_VOLUME_LISTENING") or DEFAULT_QUIET_VOLUME
    try:
        return max(0, min(100, int(setting)))
    except ValueError:
        Warn(f"MUSIC_VOLUME_LISTENING has to be a number like {DEFAULT_QUIET_VOLUME}, but is '{setting}'.")
        return DEFAULT_QUIET_VOLUME


def _wpctl(*args):
    return subprocess.run(["wpctl", *args], capture_output=True, text=True, timeout=5, check=True).stdout


def _get_volume(stream):
    return float(_wpctl("get-volume", stream).split()[1])  # "Volume: 0.40"


def _set_volume(stream, volume):
    _wpctl("set-volume", stream, f"{volume:.2f}")


def _find_music_streams():
    """Everything that is playing except for the sounds of Jarvis himself."""
    return [str(node_id) for node_id, props in get_pipewire_nodes("Stream/Output/Audio")
            if not {"pw-play", "pw-cat"} & {props.get("node.name"), props.get("application.name")}]


class MusicVolume:
    def __init__(self):
        # One thread: Jarvis does not have to wait, and turning up never overtakes turning down
        self._worker = ThreadPoolExecutor(max_workers=1)
        self._turned_down = {}  # Stream: (normal volume, quiet volume)

    def turn_down(self):
        self._run(self._turn_down)

    def turn_up(self):
        self._run(self._turn_up)

    def _run(self, action):
        if shutil.which("wpctl"):
            self._worker.submit(self._safely, action)

    @staticmethod
    def _safely(action):
        try:
            action()
        except (subprocess.SubprocessError, OSError, ValueError, IndexError) as error:
            Warn(f"Could not change the music volume: {getattr(error, 'stderr', '') or error}")

    def _turn_down(self):
        for stream in _find_music_streams():
            if stream not in self._turned_down:
                normal = _get_volume(stream)
                quiet = round(normal * get_quiet_volume() / 100, 2)
                _set_volume(stream, quiet)
                self._turned_down[stream] = normal, quiet

    def _turn_up(self):
        turned_down, self._turned_down = self._turned_down, {}
        if not turned_down:
            return
        for stream in _find_music_streams():  # The stream can be gone, for example after stopping the music
            normal, quiet = turned_down.get(stream, (None, None))
            if normal is not None and abs(_get_volume(stream) - quiet) < 0.015:  # Otherwise the user changed it
                _set_volume(stream, normal)


music_volume = MusicVolume()
