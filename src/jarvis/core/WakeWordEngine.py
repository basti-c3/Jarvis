import json
import os

from vosk import Model, KaldiRecognizer

from shared import stt_config as config
from shared.paths import STT_MODEL_PATH

# Vosk always decides for the most similar word it is allowed to understand. Without other words to choose from, almost
# everything would be a "jarvis". So give it words that sound similar and the most common ones.
SIMILAR_WORDS = """service services harvest travis nervous garage charles charlie java starving jobs harvard starts charge
hardest artist heart half car far start dark park marvel marvelous"""
COMMON_WORDS = """the be to of and a in that have it for not on with he as you do at this but his by from they we say her
she or an will my one all would there their what so up out if about who get which go me when make can like time no just him
know take people into year your good some could them see other than then now look only come its over think also back after
use two how our work first well way even new want because any these give day most us is are was were been has had did said
yes yeah okay please play stop music light lights turn"""


class WakeWordEngine:
    """Listens for "Jarvis". Runs offline with the same model as the speech recognition, needs about 3% of one core."""

    FRAME_LENGTH = 512
    # The word has to be recognized for this many frames in a row (0.3 seconds). Lower reacts faster, but on more false
    # alarms: in tests real calls lasted at least 16 frames, false alarms at most 7.
    REQUIRED_FRAMES = 10

    def __init__(self):
        if not os.path.exists(STT_MODEL_PATH):
            raise FileNotFoundError(f"No speech recognition model at {STT_MODEL_PATH}")
        vocabulary = [config.KEYWORD, "[unk]"] + SIMILAR_WORDS.split() + COMMON_WORDS.split()
        self.recognizer = KaldiRecognizer(Model(STT_MODEL_PATH), config.AUDIO_RATE, json.dumps(vocabulary))
        self._frames_with_keyword = 0

    def process(self, pcm):
        """Returns 0 if the wake word was said, otherwise -1."""
        if self.recognizer.AcceptWaveform(pcm.tobytes()):
            text = json.loads(self.recognizer.Result())["text"]
        else:
            text = json.loads(self.recognizer.PartialResult())["partial"]

        self._frames_with_keyword = self._frames_with_keyword + 1 if config.KEYWORD in text.split() else 0
        if self._frames_with_keyword < self.REQUIRED_FRAMES:
            return -1
        self._frames_with_keyword = 0
        self.recognizer.Reset()
        return 0

    def frame_length(self):
        return self.FRAME_LENGTH

    def sample_rate(self):
        return config.AUDIO_RATE
