import time
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile

from jarvis import replies
from jarvis.core import clap_samples as module
from jarvis.core.clap_samples import ClapSamples
from jarvis.core.process_command import get_end_pause, process_command


@pytest.fixture
def home(monkeypatch):
    """The lights, and a clock that can be moved on."""
    state = SimpleNamespace(now=1000, is_on=False, switched=0)

    def toggle():
        state.is_on = not state.is_on
        state.switched += 1
        return state.is_on

    monkeypatch.setattr(module, "mqtt_service", SimpleNamespace(toggle_lights=toggle, are_clap_lights_on=lambda: state.is_on))
    monkeypatch.setattr(module.time, "monotonic", lambda: state.now)
    return state


@pytest.fixture
def samples(home):
    result = ClapSamples()
    result.add(np.full(512, 7, dtype=np.int16))

    def clap(seconds_later=0):
        home.now += seconds_later
        time.sleep(0.02)  # For another file name, as the clock of Windows is not exact
        result.heard_claps(module.mqtt_service.toggle_lights())
    result.clap = clap
    return result


@pytest.fixture
def saved(clap_folder):
    return lambda: sorted(path.parent.name for path in clap_folder.glob("*/*.wav"))


def test_nobody_objects(samples, saved):
    samples.clap()
    samples.clap(seconds_later=60)
    assert saved() == ["correct", "correct"]


def test_switching_again_right_away_is_suspicious(samples, saved):
    samples.clap()
    samples.clap(seconds_later=5)
    assert saved() == ["correct", "suspicious"]


def test_mistake_after_another_noise(samples, saved, home, spoken):
    samples.clap()
    home.now += 10
    samples.report_mistake()
    assert saved() == ["wrong"] and not home.is_on
    assert spoken.is_one_of(replies.WRONG_CLAPS)


def test_mistake_after_clapping_to_undo_it(samples, saved, home):
    samples.clap()
    samples.clap(seconds_later=5)
    samples.report_mistake()
    assert saved() == ["suspicious", "wrong"]
    assert not home.is_on  # It was already undone


def test_mistake_after_undoing_it_by_voice(samples, home):
    samples.clap()
    home.is_on = False
    samples.report_mistake()
    assert not home.is_on


def test_mistake_after_missed_claps(samples, saved, home, spoken, clap_folder):
    samples.clap()
    home.now += 60
    samples.add(np.full(512, 8, dtype=np.int16))
    samples.remember()
    samples.add(np.full(512, 9, dtype=np.int16))  # "Mistake"
    samples.report_mistake()
    assert saved() == ["correct", "missed"] and home.switched == 2
    assert spoken.is_one_of(replies.MISSED_CLAPS)
    (path,) = (clap_folder / "missed").iterdir()
    assert set(soundfile.read(path, dtype="int16")[0]) == {7, 8}


def test_second_mistake_is_about_something_else(samples, saved):
    samples.clap()
    samples.report_mistake()
    samples.report_mistake()
    assert saved() == ["missed", "wrong"]


def test_nobody_there(samples, saved):
    samples.nobody_there()
    samples.clap()
    samples.nobody_there()
    assert saved() == ["wrong"]


def test_keeps_only_the_last_15_seconds(samples, clap_folder):
    for _ in range(1000):
        samples.add(np.zeros(512, dtype=np.int16))
    samples.clap()
    (path,) = (clap_folder / "correct").iterdir()
    assert soundfile.info(path).duration == pytest.approx(15, abs=0.05)


def test_lights_still_work_if_nothing_can_be_saved(samples, monkeypatch, tmp_path, home):
    (tmp_path / "file").touch()
    monkeypatch.setattr(module, "FOLDER", tmp_path / "file")
    samples.clap()
    samples.report_mistake()
    assert home.switched == 2


@pytest.mark.parametrize("command, is_mistake", [("mistake", True), ("that was a mistake", True), ("play mistake", False)])
def test_command(monkeypatch, command, is_mistake):
    calls = []
    monkeypatch.setattr(module.clap_samples, "report_mistake", lambda: calls.append(1))
    monkeypatch.setattr("jarvis.spotify.SpotifyCommand.SpotifyCommand.execute", lambda self: None)
    process_command(command)
    assert len(calls) == is_mistake
    assert get_end_pause("mistake") == module.config.KNOWN_COMMAND_END_PAUSE_LENGTH


def test_training_finds_the_last_two_sounds(clap_folder):
    from jarvis.core.train_clap_model import read_samples
    random = np.random.default_rng(0)
    audio = random.normal(0, 20, 15 * 16000)
    for seconds in (3, 3.3, 9, 9.25, 12):
        start = int(seconds * 16000)
        audio[start:start + 8000] += random.normal(0, 3000, 8000) * np.exp(-np.arange(8000) / 200)
    for label in ("missed", "wrong", "suspicious"):
        (clap_folder / label).mkdir(parents=True)
        soundfile.write(clap_folder / label / "a.wav", audio.astype(np.int16), 16000)
    sounds = read_samples(clap_folder)
    assert [name for name, _, _ in sounds] == ["clap_sample"] * 2 + ["other_sample"] * 2
    assert [seconds for _, seconds, _ in sounds[:2]] == pytest.approx([9, 9.25], abs=0.02)
