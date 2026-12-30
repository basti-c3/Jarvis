"""Hears two claps, but not speech, music or something that falls down."""
from collections import deque

import numpy as np

import shared.stt_config as config

FRAME = 128  # Samples. A clap is over after a few hundredths of a second, so the chunks are too long
SECOND = config.AUDIO_RATE / FRAME  # In frames


def _frames(seconds):
    return round(seconds * SECOND)


class ClapDetector:
    """
    A clap starts suddenly, is much louder than everything before and is over at once. A word is not over that soon.
    There have to be exactly two of them with nothing else around, which a drum or applause does not have.
    """
    MIN_LEVEL = 300  # Quieter claps do not count
    LOUDER_THAN_BEFORE = 6
    MAX_REST = 0.35  # How loud everything else may be, compared to the clap
    CLAP_LENGTH = _frames(0.09)
    MIN_DISTANCE, MAX_DISTANCE = _frames(0.15), _frames(0.5)
    MIN_QUIET_BEFORE, MIN_QUIET_AFTER = _frames(0.4), _frames(0.3)
    QUIET = 1.25  # Before and after, times the distance of the claps. Otherwise it could be a part of a beat
    ATTACK = 2  # Frames until the clap is at its loudest

    def __init__(self):
        self._levels = deque(maxlen=_frames(1.8))
        self._last_sample = 0
        self.reset()

    def reset(self):
        """Forgets what it has heard."""
        self._levels.clear()
        self._claps = []  # How many frames ago each of them was

    def process(self, audio_chunk):
        """:return: Whether somebody has just clapped twice"""
        samples = audio_chunk.astype(np.float32).flatten()
        # Differences between the samples: that is mostly the high sounds, which a clap has and a deep voice does not
        high = np.diff(samples, prepend=self._last_sample)
        self._last_sample = samples[-1]
        levels = np.sqrt(np.mean(high[:len(high) // FRAME * FRAME].reshape(-1, FRAME) ** 2, axis=1))
        return any([self._add(level) for level in levels])  # A list, so that no level is left out

    def _add(self, level):
        self._levels.append(level)
        self._claps = [age + 1 for age in self._claps if age + 1 < len(self._levels)]
        age = self.CLAP_LENGTH + self.ATTACK  # Now it is known how it went on
        if len(self._levels) > age + self.MIN_QUIET_BEFORE and self._levels[-1 - age] >= self.MIN_LEVEL and self._is_clap(age):
            self._claps.append(age)
        return len(self._claps) >= 2 and self._is_double_clap(*self._claps[-2:])

    def _is_clap(self, age):
        levels = np.array(self._levels)
        position = len(levels) - 1 - age
        peak = levels[position]
        around = levels[position - self.ATTACK:position + self.CLAP_LENGTH]
        before = levels[position - _frames(0.12):position - self.ATTACK]
        after = levels[position + self.CLAP_LENGTH:]
        return (peak == around.max() and peak >= self.LOUDER_THAN_BEFORE * np.median(before)
                and before[-3:].max() < self.MAX_REST * peak and after.max() < self.MAX_REST * peak)

    def _is_double_clap(self, first, second):
        distance = first - second
        if not self.MIN_DISTANCE <= distance <= self.MAX_DISTANCE:
            return False
        if second != max(self.MIN_QUIET_AFTER, round(self.QUIET * distance)):
            return False  # Too early, or already decided
        levels = np.array(self._levels)
        end = len(levels) - 1
        start = end - first - max(self.MIN_QUIET_BEFORE, round(self.QUIET * distance))
        if start < 0:
            return False
        claps = levels[end - first], levels[end - second]
        rest = np.concatenate([levels[start:end - first - self.ATTACK],
                               levels[end - first + self.CLAP_LENGTH:end - second - self.ATTACK],
                               levels[end - second + self.CLAP_LENGTH:]])
        return min(claps) >= self.MAX_REST * max(claps) and rest.max() < self.MAX_REST * min(claps)
