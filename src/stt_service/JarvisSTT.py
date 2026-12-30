import json
import os
from functools import lru_cache

from vosk import Model, KaldiRecognizer
import shared.stt_config as config
from shared.paths import STT_MODEL_PATH


class JarvisSTT:
    def __init__(self):
        self.model_path = STT_MODEL_PATH
        self.recognizer = None
        self.stt = None
        self._load_model()

    def _load_model(self):
        if not os.path.exists(self.model_path):
            raise Exception(f"Error: No model at path {os.path.abspath(STT_MODEL_PATH)}")

        model = Model(STT_MODEL_PATH)
        recognizer = KaldiRecognizer(model, config.AUDIO_RATE)
        self.stt = model
        self.recognizer = recognizer

    @lru_cache(maxsize=10)
    def get_recognizer_for(self, phrases):
        """Only understands these phrases, but much better: a single "yes" is otherwise often heard as "his"."""
        return KaldiRecognizer(self.stt, config.AUDIO_RATE, json.dumps([*phrases, "[unk]"]))


jarvisSTT = JarvisSTT()
