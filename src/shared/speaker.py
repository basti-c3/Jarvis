"""
Plays the sounds of Jarvis on the Anker.

Only one program at a time can use the speaker directly. When music plays on it as well (pi/setup_spotify.sh), PipeWire
has to mix both. So use PipeWire if it knows the Anker, otherwise the speaker directly.

"python -m shared.speaker" waits until PipeWire has found the Anker and prints its name for other programs.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np
import soundfile as sf

from shared.Anker import anker
from shared.utils import Warn, get_volume_factor, play_audio_file

_pipewire_speaker = None


def get_pipewire_nodes(media_class):
    """(id, properties) of all PipeWire nodes of the given class. Empty without PipeWire."""
    if shutil.which("pw-dump") is None:
        return []
    try:
        dump = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=5, check=True).stdout)
    except (subprocess.SubprocessError, OSError, ValueError):
        return []  # PipeWire is installed, but not running
    nodes = [(entry.get("id"), (entry.get("info") or {}).get("props") or {}) for entry in dump]
    return [(node_id, props) for node_id, props in nodes if props.get("media.class") == media_class]


def find_pipewire_speaker(name_substring="Anker"):
    """The name PipeWire uses for the speaker, None without PipeWire or without the speaker."""
    if shutil.which("pw-play") is None:
        return None
    for _, props in get_pipewire_nodes("Audio/Sink"):
        if name_substring.lower() in f"{props.get('node.name')} {props.get('node.description')}".lower():
            return props["node.name"]
    return None


def _play_with_pipewire(file_path, volume):
    """
    PipeWire remembers one volume for all sounds with the same role, and "Music" is the default of pw-play. So use an own
    role, do not restore any volume and put the volume into the sound itself. Then the music cannot change it.
    """
    data, rate = sf.read(file_path, dtype="float32")
    with tempfile.TemporaryDirectory() as directory:
        sound = os.path.join(directory, "sound.wav")
        sf.write(sound, np.clip(data * volume, -1.0, 1.0), rate, subtype="PCM_16")
        subprocess.run(["pw-play", "--target", _pipewire_speaker, "--media-role", "Jarvis", sound],
                       env={**os.environ, "PIPEWIRE_PROPS": "{ state.restore-props = false }"},
                       capture_output=True, text=True, timeout=30, check=True)


def play_on_speaker(file_path, volume=0.3):
    """Plays a WAV file on the Anker and waits until it is done."""
    global _pipewire_speaker
    _pipewire_speaker = _pipewire_speaker or find_pipewire_speaker()
    if _pipewire_speaker:
        try:
            _play_with_pipewire(file_path, volume * get_volume_factor())
            return
        except (subprocess.SubprocessError, OSError) as error:
            Warn(f"PipeWire could not play the sound, using the speaker directly: {getattr(error, 'stderr', '') or error}")
            _pipewire_speaker = None
    play_audio_file(file_path, anker.anker_speaker_device, anker.audio_speaker_sample_rate, volume=volume)


def main(max_seconds=20):
    end = time.monotonic() + max_seconds
    while (name := find_pipewire_speaker()) is None:
        if time.monotonic() > end:
            sys.exit("PipeWire does not know an Anker speaker. Is it plugged in?")
        time.sleep(1)
    print(name)


if __name__ == "__main__":
    main()
