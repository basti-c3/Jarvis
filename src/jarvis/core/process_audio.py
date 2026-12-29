import queue
import traceback

import numpy as np
import requests
from collections import deque

import shared.stt_config as config
from jarvis.utils import send_tts_service, stop_stt_service
from jarvis.exceptions import QuitJarvis, SpotifyConnectionError
from jarvis.core.CommandRecorder import CommandRecorder
from jarvis.core.music_volume import music_volume
from jarvis.core.play_wakeword_sound import play_wakeword_sound
from jarvis.core.process_command import process_command
from jarvis.core.silence import SilenceDetector
from shared.paths import JARVIS_AWAKEN_PATH
from jarvis.Jarvis import jarvis
from shared.stop_event import stop_event, quit_requested
from shared.utils import Warn


def continuous_processing(test_command=None):
    """
        Continuously process audio data from the queue and perform speech recognition
        to detect if a command is coming in.
     """
    try:
        _process_audio_queue(test_command)
    finally:
        music_volume.turn_up()
        # Whatever ended the loop: without this the main thread would wait forever
        stop_event.set()


def _process_audio_queue(test_command=None):
    recorder = CommandRecorder(test_command=test_command) if test_command else None
    detected_silence_time = 0
    silence = SilenceDetector()
    pre_roll_buffer = deque(maxlen=config.PRE_ROLL_SAMPLES)

    while not stop_event.is_set():
        try:
            audio_chunk = jarvis.audio_queue.get(timeout=1)
        except queue.Empty:
            continue

        # Stays True if anything below raises, so that a failed command is dropped instead of being executed again
        is_finished = True
        try:
            pre_roll_buffer.extend(audio_chunk)
            is_silent = silence.is_silent(audio_chunk, compare_to_voice=recorder is not None)
            detected_silence_time = detected_silence_time + config.BUFFER_DURATION if is_silent else 0

            if recorder:
                is_finished = recorder.add(audio_chunk.flatten(), detected_silence_time)
                if is_finished:
                    command = recorder.finish()
                    if command is not None:
                        process_command(command)
            elif jarvis.wake_word.process(audio_chunk) >= 0:
                print("Wake word detected!")
                play_wakeword_sound(str(JARVIS_AWAKEN_PATH))
                music_volume.turn_down()
                detected_silence_time = 0
                # The command can already have started before the wake word was detected
                recorder = CommandRecorder(np.fromiter(pre_roll_buffer, dtype=np.int16))
                is_finished = False
            else:
                is_finished = detected_silence_time >= config.RESET_AUDIO_BUFFER_AFTER
        except QuitJarvis:
            _shut_down()
            break
        except SpotifyConnectionError as e:
            Warn(e)
            jarvis.say("Sorry Sir, but no spotify device was found to play at.")
        except requests.RequestException as e:
            Warn(f"No connection to Spotify: {e}")
            jarvis.say("Sorry Sir, but I have problems with the internet connection.")
        except Exception as e:
            Warn(f"Error while processing audio or a command: {e}")
            traceback.print_exc()
            if recorder:
                jarvis.say("Sorry Sir, but something went terribly wrong here, please try again.")

        if is_finished:
            if recorder:
                recorder.close()
                recorder = None
                music_volume.turn_up()
            detected_silence_time = 0
            pre_roll_buffer.clear()


def _shut_down():
    """Say goodbye and stop both services. One failing step must not prevent the others."""
    quit_requested.set()
    steps = (
        lambda: jarvis.say("Shutting down. Goodbye, Sir."),
        stop_stt_service,
        lambda: send_tts_service(stop=True),
    )
    for step in steps:
        try:
            step()
        except Exception as e:
            Warn(f"Error while shutting down: {e}")
    Warn("Jarvis stopped.")
