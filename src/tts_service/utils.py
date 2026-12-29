import os
import tempfile

import soundfile as sf

from shared.speaker import play_on_speaker
from tts_service.voice import get_voice


def play(audio, sample_rate):
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "speech.wav")
        sf.write(path, audio, sample_rate, subtype="FLOAT")
        play_on_speaker(path)


def say(text: str):
    """Speaks any text and waits until it is done. German parts are marked: "Playing [de]Ein Kompliment[/de]"."""
    voice = get_voice()
    play(voice.speak(text), voice.sample_rate)
