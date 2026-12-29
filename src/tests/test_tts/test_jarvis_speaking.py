import jarvis.Jarvis
from jarvis.Jarvis import jarvis as assistant
from jarvis.exceptions import TtsServiceError


class TestCreatingAudioOutput:
    """Tests for speaking of Jarvis, so giving a text to the speech service."""

    def test_speak(self, spoken):
        assistant.say("This is a test phrase!")
        assert spoken == ["This is a test phrase!"]

    def test_failing_speech_service_does_not_raise(self, monkeypatch):
        def fail(text):
            raise TtsServiceError("no answer")

        monkeypatch.setattr(jarvis.Jarvis, "send_tts_service", fail)
        assistant.say("This is a test phrase!")
