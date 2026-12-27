import numpy as np
import pytest

from jarvis.core.silence import SilenceDetector


def last_result(*parts):
    """Feeds (level, chunks) one after the other."""
    detector = SilenceDetector()
    for level, chunks in parts:
        for _ in range(chunks):
            result = detector.is_silent(np.full(512, level, dtype=np.int16), compare_to_voice=True)
    return result


@pytest.mark.parametrize(
    "parts, silent",
    [
        ([(3000, 40), (50, 10)], True),  # Quiet room
        ([(3000, 40), (700, 10)], True),  # Music much quieter than the voice
        ([(3000, 40), (700, 100)], True),  # Also after some seconds
        ([(3000, 40), (1500, 10)], False),  # Somebody continues more quietly
        ([(3000, 40), (700, 10), (3000, 10)], False),  # Speaks again after a pause
        ([(500, 40)], False),  # A quiet voice is still a voice
    ]
)
def test_silence_is_relative_to_the_voice(parts, silent):
    assert last_result(*parts) == silent


def test_without_a_voice_the_fixed_limit_is_used():
    detector = SilenceDetector()
    assert not detector.is_silent(np.full(512, 3000, dtype=np.int16), compare_to_voice=False)
    assert not detector.is_silent(np.full(512, 700, dtype=np.int16), compare_to_voice=False)
    assert detector.is_silent(np.full(512, 50, dtype=np.int16), compare_to_voice=False)
