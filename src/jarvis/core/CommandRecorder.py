import json
import threading

import numpy as np

import shared.stt_config as config
from jarvis import replies
from jarvis.core.process_command import get_end_pause, prepare_command
from jarvis.exceptions import QuitJarvis, SttServiceError
from jarvis.Jarvis import jarvis
from jarvis.utils import SttConnection
from shared.utils import STOP_SIGNAL, Warn

SECONDS_PER_REQUEST = 0.1


class CommandRecorder:
    """
    Records one command. It is recognized while it is spoken, so that it can end as soon as the text is complete and
    does not always need a long pause.
    """

    def __init__(self, audio=np.array([], dtype=np.int16), test_command=None, is_repetition=False,
                 get_end_pause=get_end_pause, seconds_to_answer=config.INITIAL_PAUSE_TIME, phrases=()):
        """
        :param audio: What was said right before, contains the wake word and maybe the beginning of the command
        :param is_repetition: Jarvis asked to repeat the command, so it comes without the wake word
        :param get_end_pause: See process_command.py, for answers that are no commands
        :param seconds_to_answer: Time to think before he stops listening
        :param phrases: If only these are expected. They are understood better then
        """
        self.is_repetition = is_repetition
        self._get_end_pause = get_end_pause
        self._seconds_to_answer = seconds_to_answer
        self._test_command = test_command
        self._connection = None
        self._error = None
        self._waiting_audio = []  # Not sent yet
        self._length = 0  # Seconds, with the audio before the wake word
        self._seconds_since_wake_word = 0
        self._text = ""
        self._has_replied = is_repetition  # He has just said something, no "Yes, Sir?"
        if test_command is None:
            self._connection = SttConnection()
            self._request(b"start", *([json.dumps(phrases).encode()] if phrases else []))
            if len(audio):
                self._add_audio(audio)
                self._send_audio()
        self._text_at_wake_word = self._text

    def add(self, audio_chunk, silence_time):
        """:return: Whether the command is complete"""
        self._add_audio(audio_chunk)
        self._seconds_since_wake_word += len(audio_chunk) / config.AUDIO_RATE
        if sum(map(len, self._waiting_audio)) >= SECONDS_PER_REQUEST * config.AUDIO_RATE:
            self._send_audio()
            prepare_command(self._command)

        if silence_time >= config.REPLY_PAUSE_LENGTH and not self._has_replied and self._is_only_wake_word():
            self._has_replied = True
            threading.Thread(target=self._reply, daemon=True).start()  # Keep listening meanwhile

        if silence_time >= config.KNOWN_COMMAND_END_PAUSE_LENGTH and self._is_new_command():
            end_pause = self._get_end_pause(self._command)
            if end_pause is not None and silence_time >= end_pause:
                print("Command is complete.")
                return True
        if (silence_time >= config.COMMAND_END_PAUSE_LENGTH
                and self._seconds_since_wake_word >= self._seconds_to_answer + config.COMMAND_END_PAUSE_LENGTH):
            print("Detected pause in speech. Ending command capture...")
            return True
        if self._length > config.MAX_COMMAND_LENGTH:
            print(f"Maximum command length of {config.MAX_COMMAND_LENGTH} was reached. Ending command capture...")
            return True
        return False

    def finish(self):
        """:return: The command, or None if the speech service does not answer"""
        if self._test_command is not None:
            return self._test_command
        self._send_audio()
        self._request(b"finish")
        self.close()
        if self._error:
            Warn(self._error)
            jarvis.say(replies.NO_SPEECH_RECOGNITION)
            return None
        if STOP_SIGNAL in self._text:
            raise QuitJarvis()
        print(f"Command: {self._command}")
        return self._command

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None

    @property
    def _command(self):
        """The text after the wake word, or all of it if the wake word was understood as something else."""
        before, keyword, after = self._text.partition(config.KEYWORD)
        return (after if keyword else before).strip()

    def _reply(self):
        self._seconds_since_wake_word = 0
        jarvis.say(replies.WAKE_WORD)
        self._seconds_since_wake_word = 0  # The time to think starts after the reply

    def _is_only_wake_word(self):
        if self._connection is None or self._error:
            return False
        if config.KEYWORD in self._text:
            return not self._command
        # Understood as something else
        return len(self._text.split()) <= 1 or self._text == self._text_at_wake_word

    def _is_new_command(self):
        """Without the wake word in the text, a command can also be something that was said before it."""
        return config.KEYWORD in self._text or self._text != self._text_at_wake_word

    def _add_audio(self, audio):
        self._waiting_audio.append(audio)
        self._length += len(audio) / config.AUDIO_RATE

    def _send_audio(self):
        audio, self._waiting_audio = self._waiting_audio, []
        if audio:
            self._request(b"add", np.concatenate(audio).astype(np.int16).tobytes())

    def _request(self, *parts):
        if self._connection is None or self._error:
            return
        try:
            self._text = self._connection.request(*parts).lower()
        except SttServiceError as error:
            self._error = error
