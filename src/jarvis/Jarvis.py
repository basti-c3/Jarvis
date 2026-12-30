import queue
import random

from jarvis.core.music_volume import music_volume
from jarvis.exceptions import TtsServiceError
from jarvis.utils import send_tts_service
from shared.utils import SLOW_SIGNAL, Warn


class Jarvis:
    def __init__(self):
        self._wake_word = None
        self._audio_queue = None
        self._last_variants = {}  # The last one that was said of each reply

    @property
    def audio_queue(self):
        if self._audio_queue is None:
            self._audio_queue = queue.Queue()
        return self._audio_queue

    def forget_audio(self):
        """What the microphone recorded until now, e.g. the voice of Jarvis himself."""
        while True:
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                return

    @property
    def wake_word(self):
        if self._wake_word is None:
            from jarvis.core.WakeWordEngine import WakeWordEngine
            self._wake_word = WakeWordEngine()
        return self._wake_word

    def say(self, text, slower=1, **values):
        """
        Speak the text, with quiet music. Never raises for a failing speech service, as a command must not fail because of it.
        :param text: A text, or several variants (see jarvis/replies.py) of which one is chosen
        :param slower: How much longer the sounds are, e.g. 1.2. For information, where every word counts
        :param values: For the {braces} in the variants
        """
        if not isinstance(text, str):
            text = self._choose(text).format(**values)
        try:
            with music_volume.quiet():
                send_tts_service(text if slower == 1 else SLOW_SIGNAL.format(slower) + text)
        except TtsServiceError as error:
            Warn(error)

    def _choose(self, variants):
        """A random one, but not the same as the last time."""
        last = self._last_variants.get(variants)
        chosen = random.choice([variant for variant in variants if variant != last] or variants)
        self._last_variants[variants] = chosen
        return chosen


jarvis = Jarvis()
