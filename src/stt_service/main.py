import traceback

import zmq

from shared.ipc import server
from stt_service.utils import get_command_text
from shared.utils import STOP_SIGNAL, Warn


def serve():
    stt_service_server = server("tcp://127.0.0.1:5555", stream_pattern=zmq.REP)

    while True:
        msg_bytes = stt_service_server.recv()
        if STOP_SIGNAL.encode("utf-8") in msg_bytes:
            print("Received stop signal, exiting STT loop")
            break

        try:
            text = get_command_text(msg_bytes)
        except Exception as error:  # One bad request must not take the service down
            Warn(f"ERROR in STT: {error}")
            traceback.print_exc()
            text = ""
        stt_service_server.send_string(text)


if __name__ == "__main__":
    serve()
