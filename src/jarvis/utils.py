import zmq
from shared.ipc import client

from shared.utils import STOP_SIGNAL, Warn
from jarvis.exceptions import SttServiceError, TtsServiceError

STT_ADDRESS = "tcp://127.0.0.1:5555"
TTS_ADDRESS = "tcp://127.0.0.1:5556"

STT_TIMEOUT_MS = 10_000  # A command can be more than 20 seconds of audio
TTS_TIMEOUT_MS = 20_000  # The service answers after it finished speaking, the longest phrase takes 9 seconds


class SttConnection:
    """Sends the audio of one command to the speech to text service while it is recorded."""

    def __init__(self):
        self._client = client(STT_ADDRESS, stream_pattern=zmq.REQ)
        self._client.setsockopt(zmq.RCVTIMEO, STT_TIMEOUT_MS)

    def request(self, *parts):
        """b"start" (with the expected phrases as JSON), b"add" with audio or b"finish". Returns the text understood so far."""
        try:
            self._client.send_multipart(parts)
            return self._client.recv_string()
        except zmq.error.ZMQError as error:  # Mostly a timeout
            raise SttServiceError(f"ERROR in STT: Speech to text service did not respond: {error}")

    def close(self):
        self._client.close()


def stop_stt_service():
    stt_service_client = client(STT_ADDRESS, stream_pattern=zmq.REQ)
    try:
        stt_service_client.send(STOP_SIGNAL.encode("utf-8"))
    except zmq.error.Again:
        raise SttServiceError("ERROR in STT: Speech to text service is not running!")
    finally:
        stt_service_client.close()


def send_tts_service(msg=None, stop=False):
    if stop:
        msg = STOP_SIGNAL
    tts_service_client = client(TTS_ADDRESS, stream_pattern=zmq.REQ)
    try:
        tts_service_client.setsockopt(zmq.RCVTIMEO, TTS_TIMEOUT_MS)
        tts_service_client.send_string(msg)
        if tts_service_client.recv() != b"OK":
            Warn(f"TTS service could not say '{msg}', see its output for the reason.")
    except zmq.error.Again:  # timeout exception
        raise TtsServiceError("ERROR in TTS: Text to speech service did not respond within timeout!")
    finally:
        tts_service_client.close()
