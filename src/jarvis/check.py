"""
Checks everything Jarvis needs and tells what is missing:   python -m jarvis.check

Jarvis must not be running at the same time, as it uses the same microphone and speaker.
"""
import os
import re
import socket
import sys
import time

import numpy as np
import sounddevice as sd
import soundfile as sf
from dotenv import load_dotenv

from shared.Anker import anker
from shared.paths import ENV_FILE_PATH, JARVIS_AWAKEN_PATH, JARVIS_SHUTDOWN_PATH, PRECAL_AUDIOS_PATH, SRC_DIR
from shared.speaker import find_pipewire_speaker, play_on_speaker
from shared.utils import resample_audio


def check_ports():
    for port in (5555, 5556):
        with socket.socket() as sock:
            sock.settimeout(1)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Port {port} is in use. Is Jarvis already running somewhere?")
    return "free"


def check_phrases():
    source = (SRC_DIR / "tts_service" / "utils.py").read_text(encoding="utf-8")
    needed = {f"{name}.wav" for name in re.findall(r'play_audio\(\s*"(\w+)"', source)}
    needed |= {JARVIS_AWAKEN_PATH.name, JARVIS_SHUTDOWN_PATH.name, "yes.wav"}
    missing = [name for name in sorted(needed) if not (PRECAL_AUDIOS_PATH / name).exists()]
    if missing:
        raise RuntimeError(f"{len(missing)} of {len(needed)} audio files are missing in {PRECAL_AUDIOS_PATH}. "
                           "They are not in git, copy them from your computer (see README.md)")
    return f"all {len(needed)} audio files found"


def check_microphone():
    rate = int(anker.audio_mic_sample_rate)
    recording = sd.rec(rate, samplerate=rate, channels=1, dtype="int16", device=anker.anker_mic_device)
    sd.wait()
    if not recording.any():
        raise RuntimeError("The microphone only delivers silence. Is it muted?")
    return f"{sd.query_devices(anker.anker_mic_device)['name']}, {rate} Hz, " \
           f"average level {np.abs(recording.astype(int)).mean():.0f}"


def check_speaker():
    play_on_speaker(PRECAL_AUDIOS_PATH / "yes.wav")
    return find_pipewire_speaker() or sd.query_devices(anker.anker_speaker_device)['name']


def check_wake_word():
    from jarvis.core.WakeWordEngine import WakeWordEngine
    engine = WakeWordEngine()
    second = np.zeros((31, engine.frame_length()), dtype=np.int16)
    start = time.monotonic()
    if any(engine.process(frame) == 0 for frame in second):
        raise RuntimeError("Heard the wake word in silence")
    return f"needs {100 * (time.monotonic() - start):.0f}% of one processor core"


def check_speech_recognition():
    from stt_service.utils import turn_speech_to_text
    data, rate = sf.read(PRECAL_AUDIOS_PATH / "alrightskippingthesong.wav", dtype="int16")
    start = time.monotonic()
    text = turn_speech_to_text(resample_audio(data, rate, 16000).tobytes())
    if "song" not in text:
        raise RuntimeError(f"Understood '{text}' instead of 'alright skipping the song'")
    return f"{time.monotonic() - start:.1f} s for {len(data) / rate:.1f} s of speech"


def check_spotify():
    from jarvis.spotify.SpotifyApiCommunicationService import SpotifyApiCommunicationService
    devices = SpotifyApiCommunicationService().get_available_devices()
    if not devices:
        raise RuntimeError("Login works, but no device is available. Open Spotify on the device to play at.")
    return "login works"


def check_mqtt():
    broker, port = os.getenv("MQTT_BROKER"), int(os.getenv("MQTT_PORT") or 1883)
    if not broker:
        raise RuntimeError(f"MQTT_BROKER is missing in {ENV_FILE_PATH}")
    socket.create_connection((broker, port), timeout=3).close()
    return f"{broker} is reachable"


# Name, check, whether Jarvis is useless without it
CHECKS = [
    ("Ports", check_ports, True),
    ("Recorded phrases", check_phrases, True),
    ("Microphone", check_microphone, True),
    ("Speaker", check_speaker, True),
    ("Wake word", check_wake_word, True),
    ("Speech recognition", check_speech_recognition, True),
    ("Spotify", check_spotify, False),
    ("Lights and plugs (MQTT)", check_mqtt, False),
]


def main():
    load_dotenv(ENV_FILE_PATH)
    results = []
    for name, check, required in CHECKS:
        try:
            results.append(("OK", name, check()))
        except Exception as error:
            results.append(("FAIL" if required else "WARN", name, error))

    print("\n" + "-" * 60)
    for status, name, detail in results:
        print(f"{status:<5}{name}: {detail}")
    if any(status == "WARN" for status, _, _ in results):
        print("\nWARN: Jarvis works without this, only these commands fail.")
    sys.exit(1 if any(status == "FAIL" for status, _, _ in results) else 0)


if __name__ == "__main__":
    main()
