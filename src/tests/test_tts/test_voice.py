import shutil
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

import tts_service.utils as utils
from tts_service import voice as voice_module
import tts_service.phonemes as phonemes_module
from shared.utils import SLOW_SIGNAL
from tts_service.phonemes import split_languages, to_phonemes
from tts_service.voice import LOUDNESS, Voice


@pytest.fixture
def voice(monkeypatch):
    """A voice without its model, every sound is a short tone. Collects what the model gets."""
    result = Voice.__new__(Voice)
    result.settings = {"sounds": {"a": 1, "b": 2}, "blank": 9, "scales": [0.6, 1, 0.8]}
    result.sample_rate = 1000
    result.requests = []

    def run(_, inputs):
        result.requests.append(inputs)
        return [np.sin(np.arange(100 * inputs["input_lengths"][0]))[None, None] * 0.01]

    result.session = SimpleNamespace(run=run)
    monkeypatch.setattr(voice_module, "to_phonemes", lambda text: text)
    return result


def test_only_known_sounds_are_spoken(voice):
    voice.speak("a?b")
    assert voice.requests[0]["input"].tolist() == [[9, 1, 9, 2, 9]]
    assert voice.requests[0]["input_lengths"].tolist() == [5]


def test_repeated_answer_is_computed_once(voice):
    assert voice.speak("ab") is voice.speak("ab")
    assert len(voice.requests) == 1


def test_every_model_is_equally_loud(voice):
    assert np.sqrt(np.mean(voice.speak("ab") ** 2)) == pytest.approx(LOUDNESS, rel=0.05)


def test_text_without_sounds_is_an_error(voice):
    with pytest.raises(ValueError):
        voice.speak("?")


def test_say_plays_the_speech(voice, monkeypatch):
    played = []
    monkeypatch.setattr(utils, "get_voice", lambda: voice)
    monkeypatch.setattr(utils, "play_on_speaker", lambda path: played.append(sf.read(path)))
    utils.say("ab")
    (audio, rate), = played
    assert rate == 1000 and len(audio) == 500


def test_marked_sentences_are_slower(voice, monkeypatch):
    monkeypatch.setattr(utils, "get_voice", lambda: voice)
    monkeypatch.setattr(utils, "play_on_speaker", lambda path: None)
    utils.say("ab")
    utils.say(SLOW_SIGNAL.format(1.2) + "ab")  # Not the one from before, although the text is the same
    assert [request["scales"].tolist() for request in voice.requests] == [
        pytest.approx([0.6, 1, 0.8]), pytest.approx([0.6, 1.2, 0.8])]
    assert voice.requests[1]["input"].tolist() == [[9, 1, 9, 2, 9]]


@pytest.mark.parametrize("written", ["vˈʏɾtsbʊɐk", "vˈyɾtsb??k"])
def test_german_sounds_are_the_same_everywhere(monkeypatch, written):
    answer = SimpleNamespace(stdout=written.encode())
    monkeypatch.setattr(phonemes_module.subprocess, "run", lambda *args, **kwargs: answer)
    phonemes_module._espeak.cache_clear()
    assert to_phonemes("[de]Würzburg[/de]") == "vˈyɾtsbʊɾk"
    assert to_phonemes("Würzburg") == written  # Only in German
    phonemes_module._espeak.cache_clear()


def test_missing_voice_is_explained(tmp_path):
    with pytest.raises(FileNotFoundError, match="copy it from your computer"):
        Voice(tmp_path)


def test_languages_are_split():
    assert split_languages("Playing [de]Der Weg[/de] now") == [("en", "Playing"), ("de", "Der Weg"), ("en", "now")]


@pytest.mark.skipif(shutil.which("espeak-ng") is None, reason="espeak-ng is not installed")
def test_german_is_pronounced_differently():
    german, english = to_phonemes("[de]Schön, ja.[/de]"), to_phonemes("Schön, ja.")
    assert "ø" in german and german != english
    assert "," in german and german.endswith(".")
