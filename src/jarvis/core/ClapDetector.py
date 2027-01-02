"""
Hears two claps. Every sudden sound is judged by a small neural network, which learned from real claps and from bottle
caps, plates, glasses, knocking and the TV in the same room (see train_clap_model.py).
"""
import json
from collections import deque
from pathlib import Path

import numpy as np

import shared.stt_config as config

MODEL_FILE = Path(__file__).with_name("clap_model.json")
FRAME = 128  # Samples. A clap is over after a few hundredths of a second, so the chunks are too long
SECOND = config.AUDIO_RATE / FRAME  # In frames
BEFORE, AFTER = 2, 14  # How many frames of a sound are judged, before and after its loudest one started
PARTS = (1, 5), (5, 9), (9, 16)  # The start of the sound, and how it fades. In frames
BANDS = [0, 500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 7000, 8001]  # Hertz


def _frames(seconds):
    return round(seconds * SECOND)


def _spectrum(samples, size):
    """The strength of each frequency, and the frequencies."""
    window = np.hanning(len(samples) + 2)[1:-1]
    return np.abs(np.fft.rfft(samples * window, size)) ** 2 / len(samples), np.fft.rfftfreq(size, 1 / config.AUDIO_RATE)


def describe(sound):
    """How the sound is spread over the frequencies and how it fades, how loud it is and whether it rings like a plate."""
    bands = []
    for start, end in PARTS:
        strength, frequency = _spectrum(sound[start * FRAME:end * FRAME], 2048)
        bands.append([strength[(frequency >= low) & (frequency < high)].mean() for low, high in zip(BANDS, BANDS[1:])])
    bands = np.log10(np.array(bands) + 1)
    loudness = bands[0].mean()
    strength, frequency = _spectrum(sound, 4096)
    strength = strength[frequency > 400] + 1e-3
    ringing = np.log10(strength.max() / strength.mean())
    evenness = np.log10(strength).mean() - np.log10(strength.mean())
    return np.concatenate([(bands - loudness).ravel(), [loudness, ringing, evenness]])


class ClapDetector:
    MIN_LEVEL = 300  # Quieter sounds are not judged
    LOUDER_THAN_BEFORE = 6  # A clap starts suddenly
    MIN_DISTANCE, MAX_DISTANCE = _frames(0.15), _frames(0.5)
    MIN_QUIET_BEFORE, MIN_QUIET_AFTER = _frames(0.4), _frames(0.3)
    QUIET = 1.25  # Before and after, times the distance of the claps. Otherwise it could be a part of a beat
    MAX_REST = 0.35  # How loud other sounds around may be, compared to the claps
    FRAMES = _frames(2)

    def __init__(self, model_file=MODEL_FILE):
        model = json.loads(model_file.read_text())
        self.limit = model["limit"]
        self._mean, self._scale = np.array(model["mean"]), np.array(model["scale"])
        self._layers = [(np.array(weights), np.array(offsets)) for weights, offsets in model["layers"]]
        self._last_sample = 0
        self.reset()

    def reset(self):
        """Forgets what it has heard."""
        self._sound = deque(maxlen=self.FRAMES)
        self._levels = deque(maxlen=self.FRAMES)
        self._sudden = []  # How many frames ago each sudden sound was

    def process(self, audio_chunk):
        """:return: Whether somebody has just clapped twice"""
        samples = audio_chunk.astype(np.float64).flatten()
        # Differences between the samples: that is mostly the high sounds, which a clap has and a deep voice does not
        high = np.diff(samples, prepend=self._last_sample)
        self._last_sample = samples[-1]
        whole_frames = len(samples) // FRAME * FRAME
        levels = np.sqrt(np.mean(high[:whole_frames].reshape(-1, FRAME) ** 2, axis=1))
        frames = samples[:whole_frames].reshape(-1, FRAME)
        return any([self._add(frame, level) for frame, level in zip(frames, levels)])  # A list, so that no frame is left out

    def _add(self, frame, level):
        self._sound.append(frame)
        self._levels.append(level)
        self._sudden = [age + 1 for age in self._sudden if age + 1 < len(self._levels)]
        age = AFTER  # Now it is known how it went on
        if len(self._levels) > age + 20 and self._levels[-1 - age] >= self.MIN_LEVEL and self._is_sudden(age):
            self._sudden.append(age)
        return any(self._is_double_clap(first, second) for first, second in zip(self._sudden, self._sudden[1:]))

    def _is_sudden(self, age):
        levels = np.array(self._levels)
        position = len(levels) - 1 - age
        return (levels[position] == levels[position - 4:position + 11].max()
                and levels[position] >= self.LOUDER_THAN_BEFORE * np.median(levels[position - 15:position - 2]))

    def _is_double_clap(self, first, second):
        distance = first - second
        if (not self.MIN_DISTANCE <= distance <= self.MAX_DISTANCE
                or second != max(self.MIN_QUIET_AFTER, round(self.QUIET * distance))):  # Too early, or already decided
            return False
        start = first + max(self.MIN_QUIET_BEFORE, round(self.QUIET * distance))
        loud = self.MAX_REST * min(self._levels[-1 - first], self._levels[-1 - second])
        newest = list(self._levels)[-AFTER:]  # Not in the list of sudden sounds yet
        if max(newest) > loud or any(self._levels[-1 - age] > loud for age in self._sudden
                                     if age < start and age not in (first, second)):
            return False  # A beat or applause
        score = self._judge(first) + self._judge(second)
        is_clap = bool(score >= self.limit)
        print(f"Two sudden sounds, {'claps' if is_clap else 'but no claps'} ({score:.1f}, needs {self.limit:.1f})")
        return is_clap

    def _judge(self, age):
        """:return: Above 0 if it is more likely a clap than something else"""
        position = len(self._sound) - 1 - age
        sound = np.concatenate([self._sound[i] for i in range(position - BEFORE, position + AFTER)])
        values = (describe(sound) - self._mean) / self._scale
        for weights, offsets in self._layers[:-1]:
            values = np.maximum(values @ weights + offsets, 0)
        weights, offsets = self._layers[-1]
        return float(np.clip((values @ weights + offsets)[0], -6, 6))  # One sound alone should not decide
