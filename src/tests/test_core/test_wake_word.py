import json

import numpy as np
import pytest

import jarvis.core.WakeWordEngine as module
from jarvis.core.WakeWordEngine import WakeWordEngine


class FakeRecognizer:
    def __init__(self, *args):
        self.text = ""
        self.resets = 0

    def AcceptWaveform(self, data):
        return False

    def PartialResult(self):
        return json.dumps({"partial": self.text})

    def Reset(self):
        self.resets += 1


@pytest.fixture
def engine(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "STT_MODEL_PATH", str(tmp_path))
    monkeypatch.setattr(module, "Model", lambda path: None)
    monkeypatch.setattr(module, "KaldiRecognizer", FakeRecognizer)
    return WakeWordEngine()


def detections(engine, text, frames):
    engine.recognizer.text = text
    return [engine.process(np.zeros(512, dtype=np.int16)) for _ in range(frames)].count(0)


def test_wake_word_is_detected_once(engine):
    assert detections(engine, "hey jarvis", WakeWordEngine.REQUIRED_FRAMES) == 1
    assert engine.recognizer.resets == 1


def test_short_mistakes_and_other_words_are_ignored(engine):
    for _ in range(3):
        assert detections(engine, "jarvis", WakeWordEngine.REQUIRED_FRAMES - 1) == 0
        assert detections(engine, "service", 1) == 0
