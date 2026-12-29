from shared.utils import find_anker_usb_mic, find_anker_usb_speaker


class Anker:
    def __init__(self):
        self.forget_devices()

    def forget_devices(self):
        """The devices are searched (again) when they are needed the next time."""
        self._mic = None
        self._speaker = None

    def _get_mic(self):
        if self._mic is None:
            device_index, samplerate = find_anker_usb_mic()
            if 44000 <= samplerate <= 48000:  # fix this range to 48000 to get less errors
                samplerate = 48000
            self._mic = device_index, samplerate
        return self._mic

    def _get_speaker(self):
        if self._speaker is None:
            self._speaker = find_anker_usb_speaker()
        return self._speaker

    @property
    def anker_mic_device(self):
        return self._get_mic()[0]

    @property
    def audio_mic_sample_rate(self):
        return self._get_mic()[1]

    @property
    def anker_speaker_device(self):
        return self._get_speaker()[0]

    @property
    def audio_speaker_sample_rate(self):
        return self._get_speaker()[1]


anker = Anker()
