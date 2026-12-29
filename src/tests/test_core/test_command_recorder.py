import numpy as np
import pytest

import jarvis.core.CommandRecorder as module
import jarvis.core.process_command as process_command
import shared.stt_config as config
from jarvis.core.CommandRecorder import CommandRecorder
from jarvis.core.process_command import get_end_pause, prepare_command
from jarvis.exceptions import QuitJarvis, SttServiceError

CHUNK = np.zeros(512, dtype=np.int16)
KNOWN, PLAY = config.KNOWN_COMMAND_END_PAUSE_LENGTH, config.PLAY_COMMAND_END_PAUSE_LENGTH
UNKNOWN = config.INITIAL_PAUSE_TIME + config.COMMAND_END_PAUSE_LENGTH


@pytest.mark.parametrize("command, pause", [
    ("louder", KNOWN), ("turn off the lights", KNOWN), ("kitchen", KNOWN), ("make a cozy", KNOWN), ("stop", KNOWN),
    ("skip this song", KNOWN), ("pass", KNOWN), ("lights to thirty percent", KNOWN), ("volume to ten percent", KNOWN),
    ("blue light", KNOWN), ("disco mode", KNOWN),
    ("play some eminem", PLAY), ("travis play some imagine dragons", PLAY),
    ("", UNKNOWN), ("play", UNKNOWN), ("play something by", UNKNOWN), ("turn on the lights to thirty", UNKNOWN),
    ("lights", UNKNOWN), ("what time is it", UNKNOWN)])
def test_pause_depends_on_the_command(command, pause):
    assert get_end_pause(command) == pause


@pytest.fixture
def record(monkeypatch):
    """Runs the recorder. The texts are what the speech service understands, one after the other."""
    monkeypatch.setattr(module, "prepare_command", lambda command: None)

    def _record(texts, at_wake_word="jarvis", speech_seconds=1.0):
        class FakeConnection:
            is_closed = False

            def __init__(self):
                self.adds = 0

            def request(self, kind, audio=None):
                if isinstance(texts, Exception):
                    raise texts
                if kind == b"start":
                    return ""
                self.adds += 1
                return at_wake_word if self.adds == 1 else texts[min(self.adds - 2, len(texts) - 1)]

            def close(self):
                FakeConnection.is_closed = True

        monkeypatch.setattr(module, "SttConnection", FakeConnection)
        recorder = CommandRecorder(np.zeros(16000, dtype=np.int16))
        seconds = silence = 0
        while True:
            seconds += config.BUFFER_DURATION
            silence = 0 if seconds < speech_seconds else silence + config.BUFFER_DURATION
            if recorder.add(CHUNK, silence):
                break
        command = recorder.finish()
        assert FakeConnection.is_closed
        return command, seconds - speech_seconds

    return _record


@pytest.mark.parametrize("texts, at_wake_word, expected, pause", [
    (["jarvis louder"], "jarvis", "louder", KNOWN),
    (["jarvis louder"], "jarvis louder", "louder", KNOWN),  # Everything said in one breath
    (["jarvis play some eminem"], "jarvis", "play some eminem", PLAY),
    (["travis play some eminem"], "travis", "travis play some eminem", PLAY),
    (["jarvis"], "jarvis", "", UNKNOWN - 1),  # One second was speech
    (["play music java"], "play music java", "play music java", UNKNOWN - 1),  # Said before the wake word
])
def test_ends_when_the_command_is_complete(record, texts, at_wake_word, expected, pause):
    command, waited = record(texts, at_wake_word)
    assert command == expected
    assert waited == pytest.approx(pause, abs=0.1)


def test_long_command_ends(record):
    assert record(["jarvis play a"], speech_seconds=60)[1] < 0


def test_shutdown(record):
    with pytest.raises(QuitJarvis):
        record(["jarvis protocol suicide"])


def test_missing_speech_service(record, spoken):
    assert record(SttServiceError("no answer"))[0] is None
    assert spoken == ["Sorry Sir, but the speech service is not responding."]


def test_test_command_needs_no_service():
    recorder = CommandRecorder(test_command="louder")
    assert not recorder.add(CHUNK, 0)
    assert recorder.finish() == "louder"


@pytest.mark.parametrize("command, prepared, expected", [
    ("play some", False, 1), ("play some", True, 0), ("make a cozy", False, 1), ("turn off the lights", False, 0), ("", False, 0)])
def test_spotify_is_prepared_early(monkeypatch, command, prepared, expected):
    calls = []
    monkeypatch.setattr(process_command.spotify_service, "is_prepared", lambda: prepared, raising=False)
    monkeypatch.setattr(process_command.spotify_service, "prepare", lambda: calls.append(1), raising=False)
    monkeypatch.setattr(process_command.threading, "Thread", lambda target, daemon: type("T", (), {"start": lambda self: target()})())
    prepare_command(command)
    assert len(calls) == expected
