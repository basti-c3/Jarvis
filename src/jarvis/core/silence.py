from collections import deque

import numpy as np

import shared.stt_config as config


class SilenceDetector:
    """
    Decides whether somebody is speaking. A fixed limit does not work while music plays, so everything that is much
    quieter than the voice that just said the wake word counts as silence.
    """

    SPEECH_SECONDS = 8  # How long to remember how loud the voice is
    SMOOTHING_SECONDS = 0.2  # So that a single drum beat is not mistaken for speech
    RELATIVE_THRESHOLD = 0.3

    def __init__(self):
        self._levels = deque(maxlen=int(self.SPEECH_SECONDS / config.BUFFER_DURATION))
        self._smoothing = int(self.SMOOTHING_SECONDS / config.BUFFER_DURATION)

    def is_silent(self, audio_chunk, compare_to_voice):
        self._levels.append(np.abs(audio_chunk.astype(np.int32)).mean())
        if not compare_to_voice:
            return self._levels[-1] < config.SILENCE_THRESHOLD
        levels = np.array(self._levels)
        voice_level = np.percentile(levels, 90)
        return levels[-self._smoothing:].mean() < max(config.SILENCE_THRESHOLD, self.RELATIVE_THRESHOLD * voice_level)
