import numpy as np
import pytest

from tts_service.text_to_speech_dev.voice_sound import BANDS, average_spectrum, change_sound, find_pauses, shorten_pauses

RATE = 24000


def tone(seconds):
    return np.sin(np.arange(int(seconds * RATE)) * 2 * np.pi * 220 / RATE).astype(np.float32) * 0.5


def silence(seconds):
    return np.zeros(int(seconds * RATE), dtype=np.float32)


def test_long_pauses_are_shortened_and_the_speech_stays():
    audio = np.concatenate([tone(1), silence(0.9), tone(0.5), silence(0.3), tone(1)])
    result = shorten_pauses(audio, RATE)
    assert [(end - start) / RATE for start, end in find_pauses(result, RATE)] == pytest.approx([0.15, 0.15], abs=0.02)
    assert len(result) / RATE == pytest.approx(2.8, abs=0.04)


def test_short_pauses_stay():
    audio = np.concatenate([tone(1), silence(0.12), tone(1)])
    assert shorten_pauses(audio, RATE) is audio


def test_the_sound_changes_by_the_wanted_amount():
    noise = np.random.default_rng(1).normal(0, 0.1, RATE * 4).astype(np.float32)
    wanted = np.where(BANDS > 2000, 6.0, 0.0)
    difference = average_spectrum(change_sound(noise, RATE, wanted), RATE) - average_spectrum(noise, RATE)
    assert difference[BANDS > 3500] == pytest.approx(6, abs=1)
    assert difference[BANDS < 1500] == pytest.approx(0, abs=1)


def test_all_recordings_get_the_same_loudness():
    quiet, loud = (change_sound(tone(1) * volume, RATE, np.zeros(len(BANDS))) for volume in (0.1, 1))
    assert np.abs(quiet).max() == pytest.approx(np.abs(loud).max(), rel=0.01)
    assert np.abs(loud).max() <= 0.95
