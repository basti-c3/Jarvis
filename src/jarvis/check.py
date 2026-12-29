"""
Checks everything Jarvis needs and tells what is missing:   python -m jarvis.check

Jarvis must not be running at the same time, as it uses the same microphone and speaker.
"""
import os
import socket
import sys
import time

import numpy as np
import sounddevice as sd
from dotenv import load_dotenv

from shared.Anker import anker
from shared.paths import ENV_FILE_PATH
from shared.speaker import find_pipewire_speaker
from shared.utils import resample_audio
from tts_service.utils import say
from tts_service.voice import get_voice


def check_ports():
    for port in (5555, 5556):
        with socket.socket() as sock:
            sock.settimeout(1)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Port {port} is in use. Is Jarvis already running somewhere?")
    return "free"


def check_voice():
    voice = get_voice()
    voice.speak("Good evening, Sir.")  # The first time is slower
    start = time.monotonic()
    audio = voice.speak("The lights in the living room are now on.")
    return f"{time.monotonic() - start:.1f} s of computing for {len(audio) / voice.sample_rate:.1f} s of speech"


def check_microphone():
    rate = int(anker.audio_mic_sample_rate)
    recording = sd.rec(rate, samplerate=rate, channels=1, dtype="int16", device=anker.anker_mic_device)
    sd.wait()
    if not recording.any():
        raise RuntimeError("The microphone only delivers silence. Is it muted?")
    return f"{sd.query_devices(anker.anker_mic_device)['name']}, {rate} Hz, " \
           f"average level {np.abs(recording.astype(int)).mean():.0f}"


def check_speaker():
    say("At your service, Sir.")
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
    voice = get_voice()
    data, rate = (voice.speak("Alright, skipping the song!") * 32767).clip(-32768, 32767).astype(np.int16), voice.sample_rate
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
    ("Voice", check_voice, True),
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
