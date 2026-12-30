import json

from stt_service.JarvisSTT import jarvisSTT


class SpeechStream:
    """Recognizes speech while it is still being recorded."""

    def __init__(self):
        self._recognizer = jarvisSTT.recognizer
        self._finished_text = ""  # The recognizer starts a new part after every longer pause

    def start(self, phrases=None):
        """:param phrases: As JSON, if only these are expected. Everything else is "[unk]" then"""
        self._recognizer = jarvisSTT.get_recognizer_for(tuple(json.loads(phrases))) if phrases else jarvisSTT.recognizer
        self._recognizer.Reset()
        self._finished_text = ""
        return ""

    def add(self, audio_bytes):
        """Returns everything understood so far."""
        if self._recognizer.AcceptWaveform(audio_bytes):
            self._finished_text = self._join(json.loads(self._recognizer.Result())["text"])
            return self._finished_text
        return self._join(json.loads(self._recognizer.PartialResult())["partial"])

    def finish(self):
        text = self._join(json.loads(self._recognizer.FinalResult())["text"])
        print(f"Recognized: {text}")
        return text

    def _join(self, text):
        return f"{self._finished_text} {text}".strip()


def turn_speech_to_text(audio_bytes):
    stream = SpeechStream()
    stream.start()
    stream.add(audio_bytes)
    return stream.finish()
