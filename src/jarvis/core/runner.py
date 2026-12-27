import sys
import threading
import time
import traceback

import sounddevice as sd

from jarvis.Jarvis import jarvis
from jarvis.core.audio_callback import audio_callback
from jarvis.core.process_audio import continuous_processing
from shared.stop_event import stop_event, quit_requested
from shared import stt_config as config
from shared.utils import Warn
from shared.Anker import anker

MAX_SECONDS_WITHOUT_AUDIO = 10


def run_recognition(command: str = None):
    """
    Run continuous recognition. Optionally feed a test command for dev/test mode.
    Exits with an error code if it ends for any other reason than being told to, so that Jarvis can be restarted.
    """
    try:
        # Load it here: an error (e.g. a missing model) inside the audio callback would leave Jarvis deaf
        _ = jarvis.wake_word
        _listen_until_stopped(command)
    except KeyboardInterrupt:
        Warn("Stopping...")
        quit_requested.set()
    except sd.PortAudioError as error:
        Warn("Something went wrong with the audio port. Are you sure you plugged in into the configured port?")
        Warn(error)
        Warn(traceback.format_exc())
    except Exception as error:
        Warn(error)
        Warn(traceback.format_exc())
    finally:
        stop_event.set()
        Warn("Exiting core program.")

    if not quit_requested.is_set():
        sys.exit(1)


def _listen_until_stopped(command):
    last_audio_at = time.monotonic()

    def callback(*args):
        nonlocal last_audio_at
        last_audio_at = time.monotonic()
        audio_callback(*args)

    with sd.InputStream(
            device=anker.anker_mic_device,
            samplerate=anker.audio_mic_sample_rate,
            channels=config.CHANNELS,
            dtype='int16',  # Windows does not work with float32, it just silently doesnt call callback
            callback=callback,
            blocksize=int(config.BUFFER_DURATION * anker.audio_mic_sample_rate),
    ):
        threading.Thread(target=continuous_processing, args=(command,), daemon=True).start()
        print("Jarvis is listening.")
        while not stop_event.wait(1):
            # An unplugged microphone does not raise an error, there is just no audio anymore
            if time.monotonic() - last_audio_at > MAX_SECONDS_WITHOUT_AUDIO:
                raise RuntimeError("The microphone does not deliver audio anymore. Was it unplugged?")
