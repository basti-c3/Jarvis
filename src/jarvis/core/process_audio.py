import queue
import traceback

import numpy as np
import requests
from collections import deque

import shared.stt_config as config
from jarvis.utils import send_stt_service, send_tts_service
from jarvis.exceptions import QuitJarvis, SpotifyConnectionError
from jarvis.core.music_volume import music_volume
from jarvis.core.play_wakeword_sound import play_wakeword_sound
from jarvis.core.process_command import record_command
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
    is_recording_command = bool(test_command)
    ignore_initial_pause_time = 0  # Set at keyword detection
    detected_silence_time = 0
    silence = SilenceDetector()
    command_audio_buffer = np.array([], dtype=np.int16)
    pre_roll_buffer = deque(maxlen=config.PRE_ROLL_SAMPLES)

    while not stop_event.is_set():
        try:
            audio_chunk = jarvis.audio_queue.get(timeout=1)
        except queue.Empty:
            continue

        # Stays True if anything below raises, so that a failed command is dropped instead of being executed again
        reset_command = True
        try:
            pre_roll_buffer.extend(audio_chunk)
            is_silent = silence.is_silent(audio_chunk, compare_to_voice=is_recording_command)

            if ignore_initial_pause_time > 0:
                # Skip counting silence for the initial assistant audio
                ignore_initial_pause_time -= config.BUFFER_DURATION
                detected_silence_time = 0
            elif is_silent:
                detected_silence_time += config.BUFFER_DURATION
            else:
                detected_silence_time = 0

            if is_recording_command:
                reset_command, command_audio_buffer = record_command(command_audio_buffer,
                                                                     audio_chunk.flatten(),
                                                                     detected_silence_time,
                                                                     test_command)
            elif jarvis.wake_word.process(audio_chunk) >= 0:
                print("Wake word detected!")
                play_wakeword_sound(str(JARVIS_AWAKEN_PATH))
                is_recording_command = True
                music_volume.turn_down()

                # How long the assistant audio is (in seconds)
                ignore_initial_pause_time = config.INITIAL_PAUSE_TIME  # adjust to length of your "Yes?" sound

                # Include pre-roll audio
                command_audio_buffer = np.fromiter(pre_roll_buffer, dtype=np.int16)
                reset_command = False
            else:
                reset_command = detected_silence_time >= config.RESET_AUDIO_BUFFER_AFTER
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
            if is_recording_command:
                jarvis.say("Sorry Sir, but something went terribly wrong here, please try again.")

        if reset_command:
            if is_recording_command:
                music_volume.turn_up()
            is_recording_command = False
            ignore_initial_pause_time = 0
            detected_silence_time = 0
            pre_roll_buffer.clear()
            command_audio_buffer = np.array([], dtype=np.int16)


def _shut_down():
    """Say goodbye and stop both services. One failing step must not prevent the others."""
    quit_requested.set()
    steps = (
        lambda: jarvis.say("Shutting down. Goodbye, Sir."),
        lambda: send_stt_service(stop=True),
        lambda: send_tts_service(stop=True),
    )
    for step in steps:
        try:
            step()
        except Exception as e:
            Warn(f"Error while shutting down: {e}")
    Warn("Jarvis stopped.")
