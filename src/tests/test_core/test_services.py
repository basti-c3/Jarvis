import importlib
import sys
import threading
import time
import types

import pytest
import zmq

import jarvis.utils as utils
from jarvis.exceptions import SttServiceError, TtsServiceError
from shared.ipc import server
from shared.utils import STOP_SIGNAL


def start_service(monkeypatch, name, handler_name, handler):
    """Runs the main loop of a service on a free port, without loading its model."""
    fake_utils = types.ModuleType(f"{name}.utils")
    setattr(fake_utils, handler_name, handler)
    monkeypatch.setitem(sys.modules, f"{name}.utils", fake_utils)
    monkeypatch.delitem(sys.modules, f"{name}.main", raising=False)
    main = importlib.import_module(f"{name}.main")

    sock = server("tcp://127.0.0.1:0")
    monkeypatch.setattr(main, "server", lambda *args, **kwargs: sock)
    thread = threading.Thread(target=main.serve, daemon=True)
    thread.start()
    return sock.getsockopt_string(zmq.LAST_ENDPOINT), thread


def fail_on_bad(request):
    if request in ("bad", b"bad"):
        raise FileNotFoundError("missing file")
    return "text"


def test_tts_service_survives_errors_and_stops(monkeypatch):
    address, thread = start_service(monkeypatch, "tts_service", "say", fail_on_bad)
    monkeypatch.setattr(utils, "TTS_ADDRESS", address)
    utils.send_tts_service("bad")
    utils.send_tts_service("good")
    assert thread.is_alive()
    utils.send_tts_service(stop=True)
    thread.join(5)
    assert not thread.is_alive()


def test_stt_service_survives_errors_and_stops(monkeypatch):
    address, thread = start_service(monkeypatch, "stt_service", "get_command_text", fail_on_bad)
    monkeypatch.setattr(utils, "STT_ADDRESS", address)
    assert utils.send_stt_service(b"bad") == ""
    assert utils.send_stt_service(b"good") == "text"
    utils.send_stt_service(stop=True)
    thread.join(5)
    assert not thread.is_alive()


def test_speech_may_take_longer_than_three_seconds(monkeypatch):
    address, _ = start_service(monkeypatch, "tts_service", "say", lambda text: time.sleep(4))
    monkeypatch.setattr(utils, "TTS_ADDRESS", address)
    utils.send_tts_service("a long phrase")
    utils.send_tts_service(STOP_SIGNAL)


def test_missing_services_are_noticed_quickly(monkeypatch):
    monkeypatch.setattr(utils, "TTS_ADDRESS", "tcp://127.0.0.1:1")
    monkeypatch.setattr(utils, "STT_ADDRESS", "tcp://127.0.0.1:1")
    start = time.monotonic()
    with pytest.raises(TtsServiceError):
        utils.send_tts_service("hello")
    with pytest.raises(SttServiceError):
        utils.send_stt_service(b"audio")
    assert time.monotonic() - start < 6
