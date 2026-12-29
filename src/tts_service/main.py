import traceback

import zmq

from shared.ipc import server
from tts_service.utils import say
from tts_service.voice import get_voice
from shared.utils import STOP_SIGNAL, Warn, rescan_audio_devices
from shared.Anker import anker


def look_for_speaker_again():
    """The speaker may have been plugged in (again) after this service started."""
    try:
        anker.forget_devices()
        rescan_audio_devices()
    except Exception as error:
        Warn(f"ERROR in TTS: Could not look for audio devices: {error}")


def serve():
    tts_service_server = server("tcp://127.0.0.1:5556", stream_pattern=zmq.REP)

    while True:
        text_to_speak = tts_service_server.recv_string()
        if STOP_SIGNAL in text_to_speak:
            print("Received stop signal, exiting TTS loop")
            tts_service_server.send(b"OK")
            break

        try:
            say(text_to_speak)
            answer = b"OK"
        except Exception as error:  # E.g. a missing voice or a busy speaker must not take the service down
            Warn(f"ERROR in TTS: Could not say '{text_to_speak}': {error}")
            traceback.print_exc()
            answer = b"ERROR"
            look_for_speaker_again()
        tts_service_server.send(answer)


def load_voice():
    """So that the first answer does not have to wait for it."""
    try:
        get_voice().speak("Good evening, Sir.")
    except Exception as error:
        Warn(f"ERROR in TTS: Could not load the voice: {error}")


if __name__ == "__main__":
    load_voice()
    serve()
