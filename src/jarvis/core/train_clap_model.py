"""
Trains the model of the ClapDetector with a recording and the times at which each kind of sound starts (a JSON list of
[name, seconds]). Names with "clap_" are double claps, those with "other_" are sounds that are none. The recordings are
not in git. Needs scikit-learn. From the src folder:
    python -m jarvis.core.train_clap_model ../data/clap_recordings/name.wav --speech ../data/voice_training_e/wavs
With "--samples ../data/clap_samples" it also learns from everyday life. Listen to those and sort them first, see
clap_samples.py.
"""
import argparse
import json
import random
from pathlib import Path

import numpy as np
import soundfile

import shared.stt_config as config
from jarvis.core.clap_samples import CORRECT, MISSED, WRONG
from jarvis.core.ClapDetector import AFTER, BEFORE, FRAME, MODEL_FILE, ClapDetector, describe
from shared.utils import resample_audio

IGNORED = "other_claps"  # Real claps, but not two
VARIANTS = 8  # Of every sound: louder, quieter, with more noise
SPEECH_FILES = 900


class Listener(ClapDetector):
    """Collects the sudden sounds instead of judging them."""
    def __init__(self):
        super().__init__()
        self.sounds, self._count = [], 0  # Seconds and samples

    def _add(self, frame, level):
        self._count += 1
        super()._add(frame, level)
        if AFTER in self._sudden:
            sound = np.concatenate(list(self._sound)[-1 - AFTER - BEFORE:-1])
            self.sounds.append(((self._count - 1 - AFTER) * FRAME / config.AUDIO_RATE, sound))

    def _is_double_clap(self, first, second):
        return False


def find_sounds(audio):
    listener = Listener()
    listener.process(audio)
    return listener.sounds


def create_variants(sound, quiet, rng):
    yield sound
    for _ in range(VARIANTS):
        start = rng.integers(0, len(quiet) - len(sound))
        varied = np.roll(sound, rng.integers(-60, 61)) * 10 ** (rng.uniform(-3, 2) / 20)
        varied = varied + quiet[start:start + len(sound)] * rng.uniform(0, 4) + rng.normal(0, rng.uniform(1, 30), len(sound))
        yield np.clip(varied, -32768, 32767)


def read_recording(path):
    """:return: The sudden sounds as (name, seconds, samples), and the whole audio"""
    audio, rate = soundfile.read(path, dtype="int16")
    audio = resample_audio(audio, rate, config.AUDIO_RATE)
    labels = json.loads(path.with_suffix(".json").read_text())
    return [([name for name, start in labels if start <= seconds][-1], seconds, sound) for seconds, sound in find_sounds(audio)], audio


def find_pair(sounds):
    """The last two sudden sounds that could be a double clap, or nothing."""
    for first, second in zip(reversed(sounds[:-1]), reversed(sounds[1:])):
        distance = (second[0] - first[0]) * config.AUDIO_RATE / FRAME
        if ClapDetector.MIN_DISTANCE <= round(distance) <= ClapDetector.MAX_DISTANCE:
            return [first, second]
    return []


def read_samples(folder):
    """The sounds that clap_samples.py has saved. Suspicious ones are left out."""
    sounds = []
    for label, name in ((CORRECT, "clap_sample"), (MISSED, "clap_sample"), (WRONG, "other_sample")):
        for path in sorted((folder / label).glob("*.wav")):
            pair = find_pair(find_sounds(soundfile.read(path, dtype="int16")[0]))
            if not pair:
                print(f"No two sudden sounds in {label}/{path.name}")
            sounds += [(name, seconds, sound) for seconds, sound in pair]
    return sounds


def read_speech(folder, rng):
    """Speech is no clap either, and there is a lot of it."""
    examples = []
    for path in random.Random(0).sample(sorted(folder.glob("*.wav")), SPEECH_FILES):
        audio, rate = soundfile.read(path)
        audio = resample_audio((audio / np.abs(audio).max() * rng.uniform(3000, 25000)).astype(np.int16), rate, config.AUDIO_RATE)
        audio = (audio + rng.normal(0, 8, len(audio))).astype(np.int16)
        examples += [describe(sound) for _, sound in find_sounds(audio)[:4]]
    return examples


def fit(sounds, quiet, speech, rng):
    from sklearn.neural_network import MLPClassifier
    from sklearn.preprocessing import StandardScaler
    examples, is_clap = list(speech), [False] * len(speech)
    for name, _, sound in sounds:
        varied = [describe(variant) for variant in create_variants(sound, quiet, rng)]
        examples += varied
        is_clap += [name.startswith("clap_")] * len(varied)
    scaler = StandardScaler().fit(examples)
    network = MLPClassifier((16,), alpha=3, max_iter=400, random_state=0).fit(scaler.transform(examples), is_clap)
    return {"mean": scaler.mean_.round(4).tolist(), "scale": scaler.scale_.round(4).tolist(),
            "layers": [[w.round(4).tolist(), b.round(4).tolist()] for w, b in zip(network.coefs_, network.intercepts_)]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("recording", type=Path)
    parser.add_argument("--speech", type=Path, help="A folder with WAV files of somebody talking")
    parser.add_argument("--samples", type=Path, help="The folder clap_samples from the Raspberry Pi")
    parser.add_argument("--limit", type=float, default=2, help="Higher: fewer false alarms, but more claps are missed")
    args = parser.parse_args()
    rng = np.random.default_rng(0)
    sounds, audio = read_recording(args.recording)
    sounds = [sound for sound in sounds if sound[0].startswith(("clap_", "other_")) and sound[0] != IGNORED]
    if args.samples:
        sounds += read_samples(args.samples)
    quiet = audio[config.AUDIO_RATE // 2:config.AUDIO_RATE * 4]  # Every recording starts with silence
    model = fit(sounds, quiet, read_speech(args.speech, rng) if args.speech else [], rng)
    MODEL_FILE.write_text(json.dumps({"limit": args.limit, **model}))
    print(f"DONE: learned from {sum(name.startswith('clap_') for name, _, _ in sounds)} claps and {len(sounds)} sounds in total")


if __name__ == "__main__":
    main()
