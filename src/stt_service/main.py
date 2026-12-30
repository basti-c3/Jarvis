import traceback

import zmq

from shared.ipc import server
from stt_service.utils import SpeechStream
from shared.utils import STOP_SIGNAL, Warn


def serve():
    stt_service_server = server("tcp://127.0.0.1:5555", stream_pattern=zmq.REP)

    stream = SpeechStream()
    while True:
        # b"start" (with the expected phrases), b"add" with audio or b"finish". The answer is always the text understood so far
        request, *audio = stt_service_server.recv_multipart()
        if request == STOP_SIGNAL.encode("utf-8"):
            print("Received stop signal, exiting STT loop")
            break

        try:
            text = {b"start": stream.start, b"add": stream.add, b"finish": stream.finish}[request](*audio)
        except Exception as error:  # One bad request must not take the service down
            Warn(f"ERROR in STT: {error}")
            traceback.print_exc()
            text = ""
        stt_service_server.send_string(text)


if __name__ == "__main__":
    serve()
