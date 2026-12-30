import numpy as np
import pytest

import jarvis.core.CommandRecorder as module
import jarvis.core.process_command as process_command
import shared.stt_config as config
from jarvis import replies
from jarvis.core.CommandRecorder import CommandRecorder
from jarvis.core.process_command import get_end_pause, prepare_command
from jarvis.exceptions import QuitJarvis, SttServiceError

CHUNK = np.zeros(512, dtype=np.int16)
KNOWN, PLAY = config.KNOWN_COMMAND_END_PAUSE_LENGTH, config.PLAY_COMMAND_END_PAUSE_LENGTH
UNKNOWN = config.INITIAL_PAUSE_TIME + config.COMMAND_END_PAUSE_LENGTH


@pytest.mark.parametrize("command, pause", [
    ("louder", KNOWN), ("turn off the lights", KNOWN), ("kitchen", KNOWN), ("i need power", KNOWN), ("goodbye", KNOWN), ("make a cozy", KNOWN), ("stop", KNOWN),
    ("skip this song", KNOWN), ("pass", KNOWN), ("lights to thirty percent", KNOWN), ("volume to ten percent", KNOWN),
    ("blue light", KNOWN), ("disco mode", KNOWN),
    ("play some eminem", PLAY), ("travis play some imagine dragons", PLAY),
    ("", None), ("play", None), ("play something by", None), ("turn on the lights to thirty", None),
    ("lights", None), ("what time is it", None)])
def test_pause_depends_on_the_command(command, pause):
    assert get_end_pause(command) == pause


class RunAtOnce:
    def __init__(self, target, daemon):
        self.start = target


@pytest.fixture
def record(monkeypatch):
    """Runs the recorder. The texts are what the speech service understands, one after the other."""
    monkeypatch.setattr(module, "prepare_command", lambda command: None)
    monkeypatch.setattr(module.threading, "Thread", RunAtOnce)

    def _record(texts, at_wake_word="jarvis", speech_seconds=1.0, is_repetition=False):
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
        if is_repetition:
            texts, at_wake_word = texts[1:] or texts, texts[0]
            recorder = CommandRecorder(is_repetition=True)
        else:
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
    (["play music java"], "play music java", "play music java", config.REPLY_PAUSE_LENGTH + UNKNOWN),  # Said before the wake word
])
def test_ends_when_the_command_is_complete(record, texts, at_wake_word, expected, pause):
    command, waited = record(texts, at_wake_word)
    assert command == expected
    assert waited == pytest.approx(pause, abs=0.1)


@pytest.mark.parametrize("text", ["jarvis", "travis"])
def test_replies_once_if_nothing_follows(record, spoken, text):
    command, waited = record([text], at_wake_word=text)
    assert command in ("", "travis")
    assert spoken.is_one_of(replies.WAKE_WORD)
    assert waited == pytest.approx(config.REPLY_PAUSE_LENGTH + UNKNOWN, abs=0.1)  # The full time to think after the reply


@pytest.mark.parametrize("texts", [["jarvis louder"], ["jarvis play some eminem"], ["travis louder"], ["jarvis what time is it"]])
def test_no_reply_during_a_command(record, spoken, texts):
    record(texts)
    assert spoken == []


def test_replies_are_no_commands():
    for reply in replies.WAKE_WORD:  # The microphone could hear them
        assert get_end_pause(reply.lower().strip(".?")) is None


@pytest.mark.parametrize("texts, expected, pause", [
    (["louder"], "louder", KNOWN), (["jarvis louder"], "louder", KNOWN),
    (["", "what time is it"], "what time is it", config.COMMAND_END_PAUSE_LENGTH)])
def test_repeated_command_needs_no_wake_word(record, spoken, texts, expected, pause):
    command, waited = record(texts, speech_seconds=3, is_repetition=True)
    assert command == expected and spoken == []
    assert waited == pytest.approx(pause, abs=0.1)


def test_waits_quietly_for_the_repetition(record, spoken):
    command, waited = record([""], speech_seconds=0, is_repetition=True)
    assert command == "" and spoken == []  # No "Yes, Sir?" as he has just asked
    assert waited == pytest.approx(UNKNOWN, abs=0.1)


@pytest.mark.parametrize("text, pause", [("yes sir", KNOWN), ("", 5 + config.COMMAND_END_PAUSE_LENGTH)])
def test_other_answers_have_their_own_pauses(record, monkeypatch, text, pause):
    normal = CommandRecorder
    monkeypatch.setitem(globals(), "CommandRecorder", lambda **kwargs: normal(
        **kwargs, get_end_pause=lambda answer: KNOWN if "yes" in answer else None, seconds_to_answer=5))
    command, waited = record([text], speech_seconds=1 if text else 0, is_repetition=True)
    assert command == text and waited == pytest.approx(pause, abs=0.1)


def test_long_command_ends(record):
    assert record(["jarvis play a"], speech_seconds=60)[1] < 0


def test_shutdown(record):
    with pytest.raises(QuitJarvis):
        record(["jarvis protocol suicide"])


def test_missing_speech_service(record, spoken):
    assert record(SttServiceError("no answer"))[0] is None
    assert spoken.is_one_of(replies.NO_SPEECH_RECOGNITION)


def test_test_command_needs_no_service():
    recorder = CommandRecorder(test_command="louder")
    assert not recorder.add(CHUNK, 0)
    assert recorder.finish() == "louder"


@pytest.mark.parametrize("command, prepared, expected", [
    ("play some", False, 1), ("play some", True, 0), ("make a cozy", False, 1), ("good night", False, 1), ("goodbye", False, 1), ("turn off the lights", False, 0), ("", False, 0)])
def test_spotify_is_prepared_early(monkeypatch, command, prepared, expected):
    calls = []
    monkeypatch.setattr(process_command.spotify_service, "is_prepared", lambda: prepared, raising=False)
    monkeypatch.setattr(process_command.spotify_service, "prepare", lambda: calls.append(1), raising=False)
    monkeypatch.setattr(process_command.threading, "Thread", lambda target, daemon: type("T", (), {"start": lambda self: target()})())
    prepare_command(command)
    assert len(calls) == expected
