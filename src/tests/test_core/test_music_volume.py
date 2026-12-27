import json
import subprocess
from types import SimpleNamespace

import pytest

import jarvis.core.music_volume as module
from jarvis.core.music_volume import MusicVolume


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
    assert player.changes == [30, 40]


@pytest.mark.parametrize("setting, quiet", [("20", 20), ("much", 30), ("", 30), ("-5", 0)])
def test_quiet_volume_can_be_set(player, tmp_path, setting, quiet):
    (tmp_path / ".env").write_text(f"MUSIC_VOLUME_LISTENING={setting}\n")
    use("turn_down", "turn_up")
    assert player.changes == [quiet, 40]


@pytest.mark.parametrize("status, volume", [("paused", 40), ("idle", 40), ("playing", 5)])
def test_nothing_to_turn_down(player, status, volume):
    player.status, player.volume = status, volume
    use("turn_down", "turn_up")
    assert player.changes == []


def test_volume_changed_by_the_user_is_kept(player):
    use("turn_down", lambda: setattr(player, "volume", 25), "turn_up")
    assert player.volume == 25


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
