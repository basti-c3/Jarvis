import numpy as np
import pytest

from jarvis.core.ClapDetector import ClapDetector

RATE = 16000


def hear(times, sound_length=0.012, seconds=4, loudness=8000, noise=60, judge=5):
    """Plays short noises at these times. Returns when two claps were detected. The model only judges if judge is None."""
    random = np.random.default_rng(0)
    audio = random.normal(0, noise, seconds * RATE)
    for time in times:
        start = int(time * RATE)
        sound = random.normal(0, loudness / 3, RATE // 2) * np.exp(-np.arange(RATE // 2) / RATE / sound_length)
        audio[start:start + len(sound)] += sound[:len(audio) - start]
    detector = ClapDetector()
    if judge is not None:
        detector._judge = lambda age: judge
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


def test_sounds_that_are_no_claps_do_not_count():
    assert hear([1, 1.3], judge=-1) == []


def test_model_rejects_long_hissing():
    assert hear([1, 1.4], sound_length=0.15, judge=None) == []


def test_model_rejects_ringing_like_a_plate():
    audio = np.random.default_rng(0).normal(0, 20, 4 * RATE)
    for start in (RATE, int(1.3 * RATE)):
        time = np.arange(RATE) / RATE
        audio[start:start + RATE] += 9000 * np.sin(2 * np.pi * 3100 * time) * np.exp(-time / 0.08)
    detector = ClapDetector()
    assert not any([detector.process(chunk) for chunk in audio.astype(np.int16)[:len(audio) // 512 * 512].reshape(-1, 512)])


def test_one_good_sound_alone_does_not_decide():
    detector = ClapDetector()
    detector._layers = [(np.zeros((39, 1)), np.array([100.0]))]
    detector._sound.extend(np.ones((40, 128)))
    assert detector._judge(20) == 6


def test_quiet_sounds_do_not_count():
    assert hear([1, 1.3], loudness=500, noise=10) == []


def test_forgets_what_was_before_a_command():
    detector = ClapDetector()
    detector.process(np.ones(512, dtype=np.int16))
    detector.reset()
    assert not detector.process(np.zeros(512, dtype=np.int16))
