import numpy as np
import pytest

from jarvis.core.ClapDetector import ClapDetector

RATE = 16000


def hear(times, sound_length=0.012, seconds=4, loudness=8000, noise=60):
    """Plays short noises at these times. Returns when two claps were detected."""
    random = np.random.default_rng(0)
    audio = random.normal(0, noise, seconds * RATE)
    for time in times:
        start = int(time * RATE)
        sound = random.normal(0, loudness / 3, RATE // 2) * np.exp(-np.arange(RATE // 2) / RATE / sound_length)
        audio[start:start + len(sound)] += sound[:len(audio) - start]
    detector = ClapDetector()
    chunks = np.clip(audio, -32768, 32767).astype(np.int16)[:len(audio) // 512 * 512].reshape(-1, 512)
    return [number * 512 / RATE for number, chunk in enumerate(chunks) if detector.process(chunk)]


@pytest.mark.parametrize("distance", [0.2, 0.3, 0.45])
@pytest.mark.parametrize("loudness", [5000, 30000])
def test_two_claps_are_heard_once(distance, loudness):
    (heard_at,) = hear([1, 1 + distance], loudness=loudness)
    assert heard_at < 1 + 2.25 * distance + 0.2


@pytest.mark.parametrize("times", [
    [], [1], [1, 1.05], [1, 1.8],  # Too close or too far apart
    [1, 1.3, 1.6], [1, 1.3, 1.6, 1.9],
    np.arange(1, 3.5, 0.45), np.arange(1, 3.5, 0.25)])  # A beat, also its beginning and its end
def test_other_numbers_of_claps(times):
    assert hear(times) == []


def test_longer_sounds_are_no_claps():
    assert hear([1, 1.4], sound_length=0.15) == []


def test_quiet_sounds_do_not_count():
    assert hear([1, 1.3], loudness=500, noise=10) == []


def test_forgets_what_was_before_a_command():
    detector = ClapDetector()
    detector.process(np.ones(512, dtype=np.int16))
    detector.reset()
    assert not detector.process(np.zeros(512, dtype=np.int16))
