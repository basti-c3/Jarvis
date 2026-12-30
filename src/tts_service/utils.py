import os
import re
import tempfile

import soundfile as sf

from shared.speaker import play_on_speaker
from shared.utils import SLOW_SIGNAL
from tts_service.voice import get_voice

SLOWER = re.compile(re.escape(SLOW_SIGNAL).replace(r"\{\}", r"([\d.]+)"))


def play(audio, sample_rate):
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "speech.wav")
        sf.write(path, audio, sample_rate, subtype="FLOAT")
        play_on_speaker(path)


def say(text: str):
    """Speaks any text and waits until it is done. German parts are marked: "Playing [de]Ein Kompliment[/de]".
    With SLOW_SIGNAL in front it is spoken more slowly."""
    voice = get_voice()
    signal = SLOWER.match(text)
    audio = voice.speak(text[signal.end():], float(signal.group(1))) if signal else voice.speak(text)
    play(audio, voice.sample_rate)
