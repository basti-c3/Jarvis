"""
Collects sounds from everyday life to train the clap detection (see train_clap_model.py). Whenever two claps are heard,
or you say that one of them was missed, the last 15 seconds are saved. The folder says what it was, so to correct it,
move the file. Nothing of this leaves the computer.

correct:     Two claps were heard, and nobody objected
suspicious:  The lights were switched again right away, so it is not clear. Not used for the training
wrong:       It was another noise: you said "mistake", or nobody was there
missed:      You clapped twice, but it was not heard
"""
import time
from collections import deque
from datetime import datetime

import numpy as np
import soundfile

import shared.stt_config as config
from jarvis import replies
from jarvis.Jarvis import jarvis
from jarvis.mqtt.MqttService import mqtt_service
from shared.paths import BASE_DIR
from shared.utils import Warn

FOLDER = BASE_DIR / "data" / "clap_samples"
CORRECT, SUSPICIOUS, WRONG, MISSED = "correct", "suspicious", "wrong", "missed"
SECONDS = 15
SECONDS_TO_SWITCH_AGAIN = 15  # Then the first time was probably a mistake
SECONDS_TO_OBJECT = 30  # After that, "mistake" means that a clap was missed


class ClapSamples:
    def __init__(self):
        self._audio = deque(maxlen=round(SECONDS / config.BUFFER_DURATION))
        self._before_command = None
        self._heard = []  # (time, file) of the last double claps that belong together
        self._are_lights_on = None  # What the last one did

    def add(self, audio_chunk):
        self._audio.append(audio_chunk.flatten())

    def remember(self):
        """At the wake word, as "Jarvis, mistake" is about what was before."""
        self._before_command = list(self._audio)

    def heard_claps(self, are_lights_on):
        now = time.monotonic()
        if self._heard and now - self._heard[-1][0] <= SECONDS_TO_SWITCH_AGAIN:
            self._label(-1, SUSPICIOUS)
        else:
            self._heard = []
        self._heard.append((now, self._save(self._audio, CORRECT)))
        self._are_lights_on = are_lights_on

    def nobody_there(self):
        """The phone is missing and nobody answered, so the last claps were none."""
        if self._heard:
            self._label(-1, WRONG)
            self._heard = []

    def report_mistake(self):
        """Somebody said "mistake": either another noise was taken for claps, or claps were missed."""
        if self._heard and time.monotonic() - self._heard[-1][0] <= SECONDS_TO_OBJECT:
            is_undone = len(self._heard) % 2 == 0 or mqtt_service.are_clap_lights_on() != self._are_lights_on
            if len(self._heard) > 1:
                self._label(-1, SUSPICIOUS)  # Either another mistake, or you clapped to undo the first one
            self._label(0, WRONG)
            self._heard = []
            answer = replies.WRONG_CLAPS
        else:
            self._save(self._before_command or self._audio, MISSED)
            is_undone = False
            answer = replies.MISSED_CLAPS
        if not is_undone:
            mqtt_service.toggle_lights()
        jarvis.say(answer)

    def _label(self, index, label):
        heard_at, path = self._heard[index]
        if path is None:
            return
        new_path = FOLDER / label / path.name
        try:
            new_path.parent.mkdir(parents=True, exist_ok=True)
            path.replace(new_path)
            self._heard[index] = heard_at, new_path
            print(f"Clap sample {path.name} is now {label}")
        except OSError as error:
            Warn(f"Could not move a clap sample: {error}")

    @staticmethod
    def _save(audio, label):
        """Returns the file, or None if it did not work. The lights are more important."""
        path = FOLDER / label / f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}.wav"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            soundfile.write(path, np.concatenate(list(audio) or [np.zeros(0, np.int16)]).astype(np.int16), config.AUDIO_RATE)
        except (OSError, RuntimeError) as error:
            Warn(f"Could not save a clap sample: {error}")
            return None
        print(f"Saved clap sample {label}/{path.name}")
        return path


clap_samples = ClapSamples()
