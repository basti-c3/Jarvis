import numpy as np

from jarvis.exceptions import SttServiceError
from jarvis.Jarvis import jarvis
from jarvis.utils import send_stt_service
from shared.utils import Warn


def transcribe_command(audio_buffer: np.ndarray):
    """
        Send full command audio to STT service and return text, or None if the service does not answer
    """
    try:
        return send_stt_service(audio_buffer.tobytes())
    except SttServiceError as error:
        Warn(error)
        jarvis.say("Sorry Sir, but the speech service is not responding.")
        return None
