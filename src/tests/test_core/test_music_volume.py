import json
import subprocess
from types import SimpleNamespace

import pytest

import jarvis.Jarvis as jarvis_module
import jarvis.core.music_volume as module
from jarvis.core.music_volume import MusicVolume
from jarvis.exceptions import TtsServiceError


@pytest.fixture
def player(monkeypatch, tmp_path):
    """Answers like Soloist."""
    state = SimpleNamespace(status="playing", volume=40, changes=[], broken=False)

    def run(command, **kwargs):
        if state.broken:
            raise subprocess.CalledProcessError(2, command, stderr="connection failed")
        if command[2] == "volume":
            state.volume = int(command[3])
            state.changes.append(state.volume)
        answer = {"type": "playback_state", "status": state.status, "volume": state.volume}
        return SimpleNamespace(stdout=json.dumps(answer))

    (tmp_path / "soloist").touch()
    monkeypatch.setattr(module, "ENV_FILE_PATH", str(tmp_path / ".env"))
    monkeypatch.setattr(module, "SOLOIST_PATH", str(tmp_path / "soloist"))
    monkeypatch.setattr(module.subprocess, "run", run)
    return state


def use(*steps):
    music = MusicVolume()
    for step in steps:
        step() if callable(step) else getattr(music, step)()
        music._worker.submit(lambda: None).result()  # Wait until it is done


def test_music_is_turned_down_and_up_again(player):
    use("turn_down", "turn_down", "turn_up", "turn_up")
    assert player.changes == [16, 40]


@pytest.mark.parametrize("setting, quiet", [("20", 8), ("much", 16), ("", 16), ("-5", 0)])
def test_quiet_volume_can_be_set(player, tmp_path, setting, quiet):
    (tmp_path / ".env").write_text(f"MUSIC_VOLUME_LISTENING={setting}\n")
    use("turn_down", "turn_up")
    assert player.changes == [quiet, 40]


def test_nothing_to_turn_down(player):
    player.volume = 0
    use("turn_down", "turn_up")
    assert player.changes == []


def test_music_started_by_a_command_is_quiet_from_the_beginning(player):
    player.status = "paused"
    use("turn_down", lambda: setattr(player, "status", "playing"), "turn_down", "turn_up", "turn_up")
    assert player.changes == [16, 40]


def test_player_that_resets_its_volume_is_turned_down_again(player):
    use("turn_down", lambda: setattr(player, "volume", 40), "turn_down", "turn_up", "turn_up")
    assert player.changes == [16, 16, 40]


def test_volume_changed_by_the_user_is_kept(player):
    use("turn_down", lambda: setattr(player, "volume", 25), "turn_up")
    assert player.volume == 25


def test_new_volume_is_used_after_the_answer(player):
    new_volumes = []
    music = MusicVolume()
    music.turn_down()
    new_volumes.append(music.change(lambda volume: volume + 10))
    assert player.volume == 16  # Still quiet, as Jarvis answers now
    new_volumes.append(music.change(lambda volume: volume + 10))
    music.turn_up()
    music._worker.submit(lambda: None).result()
    assert new_volumes == [50, 60] and player.changes == [16, 60]


@pytest.mark.parametrize("status", ["playing", "paused"])
def test_volume_can_be_changed_without_turning_down(player, status):
    player.status = status
    assert MusicVolume().change(lambda volume: 250) == 100
    assert player.volume == 100


def test_change_starts_at_the_volume_set_by_the_user(player):
    music = MusicVolume()
    music.turn_down()
    music._worker.submit(lambda: None).result()
    player.volume = 25
    assert music.change(lambda volume: volume + 10) == 35
    music.turn_up()
    music._worker.submit(lambda: None).result()
    assert player.volume == 35


def test_volume_changed_by_starting_music_is_corrected(player):
    music = MusicVolume()
    music.turn_down()
    assert music.change(lambda volume: 25) == 25
    player.volume = 80  # The player starts something new
    assert music.change(lambda volume: 25) == 25
    music.turn_up()
    music._worker.submit(lambda: None).result()
    assert player.volume == 25


def test_change_without_a_working_player(player, monkeypatch, tmp_path):
    player.broken = True
    assert MusicVolume().change(lambda volume: 50) is None
    monkeypatch.setattr(module, "SOLOIST_PATH", str(tmp_path / "missing"))
    assert MusicVolume().change(lambda volume: 50) is None


def test_paused_music_gets_its_volume_back(player):
    use("turn_down", lambda: setattr(player, "status", "paused"), "turn_up")
    assert player.volume == 40


def test_broken_player_does_not_disturb_jarvis(player):
    player.broken = True
    use("turn_down", "turn_up")
    assert player.changes == []


def test_nothing_happens_without_the_player(player, monkeypatch, tmp_path):
    monkeypatch.setattr(module, "SOLOIST_PATH", str(tmp_path / "missing"))
    use("turn_down", "turn_up")
    assert player.changes == []


@pytest.fixture
def heard(player, monkeypatch):
    """What Jarvis says and the volume of the music at that time."""
    texts = []
    music = MusicVolume()

    def speak(text):
        music._worker.submit(lambda: None).result()
        texts.append((text, player.volume))

    monkeypatch.setattr(jarvis_module, "music_volume", music)
    monkeypatch.setattr(jarvis_module, "send_tts_service", speak)
    return SimpleNamespace(texts=texts, music=music, wait=lambda: music._worker.submit(lambda: None).result())


def test_music_is_quiet_while_he_speaks(player, heard):
    jarvis_module.jarvis.say("Without a command.")
    heard.wait()
    assert heard.texts == [("Without a command.", 16)] and player.volume == 40


def test_music_that_starts_during_a_command_is_quiet_until_its_end(player, heard):
    player.status = "paused"
    heard.music.turn_down()  # He listens
    heard.wait()
    player.status = "playing"
    jarvis_module.jarvis.say("Playing your song.")
    jarvis_module.jarvis.say("Another sentence.")
    heard.wait()
    assert heard.texts == [("Playing your song.", 16), ("Another sentence.", 16)] and player.volume == 16
    heard.music.turn_up()
    heard.wait()
    assert player.changes == [16, 40]


def test_music_gets_its_volume_back_if_he_cannot_speak(player, heard, monkeypatch):
    def fail(text):
        raise TtsServiceError("no answer")

    monkeypatch.setattr(jarvis_module, "send_tts_service", fail)
    jarvis_module.jarvis.say("Nobody hears this.")
    heard.wait()
    assert player.changes == [16, 40]
