import subprocess
import sys
import threading

import pytest

import jarvis.core.runner as runner
import shared.Anker as anker_module
from jarvis.Jarvis import jarvis as assistant
from shared.Anker import Anker
from shared.paths import SRC_DIR
from shared.stop_event import quit_requested, stop_event


@pytest.fixture
def run(monkeypatch):
    class Stream:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            pass

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(runner.sd, "InputStream", Stream)
    monkeypatch.setattr(assistant, "_wake_word", object())
    monkeypatch.setattr(anker_module, "find_anker_usb_mic", lambda: (1, 48000))
    runner.anker.forget_devices()

    def _run(worker):
        stop_event.clear()
        quit_requested.clear()
        monkeypatch.setattr(runner, "continuous_processing", worker)
        runner.run_recognition()

    yield _run
    runner.anker.forget_devices()
    stop_event.clear()
    quit_requested.clear()


def test_quitting_is_no_error(run):
    def worker(command):
        quit_requested.set()
        stop_event.set()

    run(worker)


def test_crashed_worker_ends_with_an_error(run):
    with pytest.raises(SystemExit) as error:
        run(lambda command: stop_event.set())
    assert error.value.code == 1


def test_silent_microphone_ends_with_an_error(run, monkeypatch):
    monkeypatch.setattr(runner, "MAX_SECONDS_WITHOUT_AUDIO", 0.5)
    release = threading.Event()
    with pytest.raises(SystemExit):
        run(lambda command: release.wait(5))
    release.set()


def test_microphone_rate_does_not_depend_on_the_order(monkeypatch):
    monkeypatch.setattr(anker_module, "find_anker_usb_mic", lambda: (7, 44100.0))
    device_first, rate_first = Anker(), Anker()
    assert (device_first.anker_mic_device, device_first.audio_mic_sample_rate) == (7, 48000)
    assert (rate_first.audio_mic_sample_rate, rate_first.anker_mic_device) == (48000, 7)


def test_speech_output_needs_no_torch():
    """They are only needed for the training and not installed on the Raspberry Pi."""
    code = "import sys; sys.modules['torch'] = sys.modules['TTS'] = None; import tts_service.main, jarvis.check"
    subprocess.run([sys.executable, "-c", code], check=True, cwd=SRC_DIR)
