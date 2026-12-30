import queue
from types import SimpleNamespace

import numpy as np
import pytest
import requests

import jarvis.core.process_audio as process_audio
import shared.stt_config as config
from jarvis import replies
from jarvis.Jarvis import jarvis as assistant
from jarvis.exceptions import QuitJarvis, SpotifyConnectionError
from shared.stop_event import stop_event

CHUNK = np.zeros(512, dtype=np.int16)
CHUNKS_PER_COMMAND = int((config.INITIAL_PAUSE_TIME + config.RESET_AUDIO_BUFFER_AFTER) / config.BUFFER_DURATION) + 5


class FakeWakeWord:
    """Detects the wake word in the very first chunk only, or whenever the given chunks are reached."""

    def __init__(self, detect_at=(0,)):
        self.detect_at = detect_at
        self.count = -1

    def process(self, chunk):
        self.count += 1
        return 0 if self.count in self.detect_at else -1


class FakeRecorder:
    """Ends every command after 20 chunks."""

    def __init__(self, audio=None, test_command=None, is_repetition=False, **kwargs):
        self.count = 0
        self.is_repetition = is_repetition

    def add(self, audio_chunk, silence_time):
        self.count += 1
        return self.count == 20

    def finish(self):
        return "play hello"

    def close(self):
        pass


@pytest.fixture
def run(monkeypatch):
    """Runs the loop on silent chunks. Returns how often the command was executed."""
    monkeypatch.setattr(process_audio, "stop_stt_service", lambda: None)
    monkeypatch.setattr(process_audio, "send_tts_service", lambda **kwargs: None)

    def _run(action, commands=3, detect_at=(0,), takes_repetition=False):
        executed = []

        def execute(command_str, is_repetition):
            executed.append(command_str)
            return action(is_repetition) if takes_repetition else action()

        chunks = [CHUNK] * (CHUNKS_PER_COMMAND * commands)

        class Queue:
            def get(self, timeout):
                if not chunks:
                    stop_event.set()
                    return CHUNK
                return chunks.pop()

            def get_nowait(self):
                raise queue.Empty

        stop_event.clear()
        monkeypatch.setattr(assistant, "_wake_word", FakeWakeWord(detect_at))
        monkeypatch.setattr(assistant, "_audio_queue", Queue())
        monkeypatch.setattr(process_audio, "CommandRecorder", FakeRecorder)
        monkeypatch.setattr(process_audio, "process_command", execute)
        process_audio.continuous_processing()
        assert stop_event.is_set()
        return len(executed), len(chunks)

    yield _run
    stop_event.clear()


def raising(error):
    def action():
        raise error

    return action


@pytest.mark.parametrize("error", [SpotifyConnectionError("no device"), ValueError("anything")])
def test_failed_command_is_executed_only_once(run, spoken, error):
    executions, _ = run(raising(error))
    assert executions == 1
    assert len(spoken) == 1


def test_says_that_the_internet_is_the_problem(run, spoken):
    run(raising(requests.exceptions.ReadTimeout("no answer")))
    assert spoken.is_one_of(replies.NO_INTERNET)


def test_successful_command_is_executed_only_once(run):
    assert run(lambda: None)[0] == 1


def test_listens_again_only_once(run, monkeypatch):
    tries, events = [], []
    monkeypatch.setattr(process_audio, "music_volume", SimpleNamespace(
        turn_down=lambda: events.append("down"), turn_up=lambda: events.append("up")))
    monkeypatch.setattr(assistant, "forget_audio", lambda: events.append("forget"))

    def not_understood(is_repetition):
        tries.append(is_repetition)
        events.append("command")
        return not is_repetition

    run(not_understood, takes_repetition=True)
    assert tries == [False, True]  # The second one without the wake word
    assert events[:5] == ["down", "command", "forget", "command", "up"]  # Quiet music until the end


@pytest.mark.parametrize("are_on", [True, False])
def test_two_claps_switch_the_lights(run, monkeypatch, are_on):
    calls = []

    class FakeDetector:
        count = 0

        def process(self, chunk):
            self.count += 1
            return self.count == 5

        def reset(self):
            calls.append("reset")

    monkeypatch.setattr(process_audio, "ClapDetector", FakeDetector)
    monkeypatch.setattr(process_audio.mqtt_service, "toggle_lights", lambda: calls.append("lights") or are_on)
    monkeypatch.setattr(process_audio.presence, "check", lambda: calls.append("check"))
    assert run(lambda: None)[0] == 1
    assert calls == ["reset", "lights"] + ["check"] * are_on  # Not during the command before


def test_asks_for_presence_and_gets_the_answer(run, monkeypatch):
    events, questions = [], [True]
    monkeypatch.setattr(process_audio, "music_volume", SimpleNamespace(
        turn_down=lambda: events.append("down"), turn_up=lambda: events.append("up")))
    monkeypatch.setattr(assistant, "forget_audio", lambda: events.append("forget"))
    monkeypatch.setattr(process_audio, "presence", SimpleNamespace(
        check=lambda: None, get_end_pause=None, has_to_ask=lambda: bool(questions) and questions.pop(),
        ask=lambda: events.append("ask"), answer=lambda text: events.append(text)))
    # The first command comes before the question, the next one after it
    assert run(lambda: events.append("command"), commands=4, detect_at=(0, 5))[0] == 2
    assert events[:3] == ["down", "command", "up"]
    assert events[3:8] == ["down", "ask", "forget", "play hello", "up"]  # The answer is not executed as a command
    assert events[8:11] == ["down", "command", "up"]


def test_forgets_its_own_voice(monkeypatch):
    audio = queue.Queue()
    monkeypatch.setattr(assistant, "_audio_queue", audio)
    audio.put(CHUNK)
    audio.put(CHUNK)
    assistant.forget_audio()
    assert audio.empty()


def test_next_command_works_after_a_failed_one(run):
    # Second detection is counted in chunks outside of a recording
    assert run(raising(ValueError("anything")), commands=4, detect_at=(0, 20))[0] == 2


def test_quit_ends_the_loop_even_if_the_goodbye_fails(run, monkeypatch):
    stopped = []

    def fail(*args):
        raise RuntimeError("no speaker")

    monkeypatch.setattr(assistant, "say", fail)
    monkeypatch.setattr(process_audio, "stop_stt_service", lambda: stopped.append("stt"))
    monkeypatch.setattr(process_audio, "send_tts_service", lambda stop: stopped.append("tts"))
    executions, chunks_left = run(raising(QuitJarvis()))
    assert executions == 1
    assert chunks_left > 0
    assert stopped == ["stt", "tts"]


@pytest.mark.parametrize("error", [None, ValueError("broken"), SpotifyConnectionError("no device"), QuitJarvis()])
def test_music_is_quiet_only_during_a_command(run, monkeypatch, error):
    events = []

    class FakeMusic:
        def turn_down(self):
            events.append("down")

        def turn_up(self):
            events.append("up")

    def action():
        events.append("command")
        if error:
            raise error

    monkeypatch.setattr(process_audio, "music_volume", FakeMusic())
    run(action)
    assert events[:3] == ["down", "command", "up"]
    assert events.count("down") == 1
