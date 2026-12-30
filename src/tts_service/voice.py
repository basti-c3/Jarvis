"""
The voice of Jarvis: turns any text into speech. German parts are marked: "Playing [de]Ein Kompliment[/de]."

The voice consists of two files in models/jarvis_voice, made by text_to_speech_dev/export_voice.py. For another voice or
a bigger model, only these two have to be replaced. To try it out, from the src folder:
    python -m tts_service.voice "Good evening, Sir."
"""
import argparse
import json
import time
from functools import lru_cache

import numpy as np

from shared.paths import VOICE_DIR
from tts_service.phonemes import to_phonemes

LOUDNESS = 0.21  # Every sentence and every model gets the same average loudness


def _set_loudness(audio):
    peak = np.abs(audio).max()
    if peak == 0:
        return audio
    speech = audio[np.abs(audio) > 0.02 * peak]  # Without the pauses
    return audio * (LOUDNESS / np.sqrt(np.mean(speech ** 2)))


class Voice:
    def __init__(self, folder=VOICE_DIR):
        model_path, settings_path = folder / "jarvis_voice.onnx", folder / "jarvis_voice.json"
        if not model_path.exists() or not settings_path.exists():
            raise FileNotFoundError(f"The voice is missing in {folder}. It is not in git, copy it from your computer "
                                    "(see README.md)")
        import onnxruntime  # Imported here, as everything except speaking works without it
        self.settings = json.loads(settings_path.read_text(encoding="utf-8"))
        self.sample_rate = self.settings["sample_rate"]
        self.session = onnxruntime.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])

    def to_numbers(self, text):
        """The number of each sound, with a blank around each. Sounds the voice does not know are left out."""
        sounds, blank = self.settings["sounds"], self.settings["blank"]
        numbers = [blank]
        for sound in to_phonemes(text):
            if sound in sounds:
                numbers += [sounds[sound], blank]
        return numbers

    @lru_cache(maxsize=50)  # The usual answers are only computed once
    def speak(self, text, slower=1):
        numbers = self.to_numbers(text)
        if len(numbers) == 1:
            raise ValueError("There is nothing to say in this text")
        variation, length, length_variation = self.settings["scales"]
        scales = [variation, length * slower, length_variation]
        audio = self.session.run(None, {"input": np.array([numbers], dtype=np.int64),
                                        "input_lengths": np.array([len(numbers)], dtype=np.int64),
                                        "scales": np.array(scales, dtype=np.float32)})[0]
        return _set_loudness(audio.reshape(-1))


@lru_cache(maxsize=1)
def get_voice():
    return Voice()


def main():
    from tts_service.utils import play
    parser = argparse.ArgumentParser()
    parser.add_argument("text")
    parser.add_argument("--slower", type=float, default=1, help="How much longer the sounds are, e.g. 1.2")
    parser.add_argument("--save", help="Save to this WAV file instead of playing")
    args = parser.parse_args()
    voice = get_voice()
    voice.speak("Good evening, Sir.")  # The first time is slower
    start = time.perf_counter()
    audio = voice.speak(args.text, args.slower)
    print(f"Computed {len(audio) / voice.sample_rate:.1f} s of speech in {time.perf_counter() - start:.2f} s")
    if args.save:
        import soundfile
        soundfile.write(args.save, np.clip(audio, -1, 1), voice.sample_rate)
    else:
        play(audio, voice.sample_rate)


if __name__ == "__main__":
    main()
