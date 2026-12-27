import subprocess
from types import SimpleNamespace

import pytest

import jarvis.core.music_volume as module
from jarvis.core.music_volume import MusicVolume


@pytest.fixture
def pipewire(monkeypatch, tmp_path):
    """Two sounds are playing: music (7) and a phrase of Jarvis (9)."""
    state = SimpleNamespace(volumes={"7": 0.9, "9": 1.0}, changes=[], broken=False)
    names = {"7": "soloist", "9": "pw-play"}

    def run(command, **kwargs):
        if state.broken:
            raise subprocess.CalledProcessError(1, command, stderr="no connection")
        _, action, stream, *volume = command
        if action == "set-volume":
            state.volumes[stream] = float(volume[0])
            state.changes.append((stream, float(volume[0])))
        return SimpleNamespace(stdout=f"Volume: {state.volumes[stream]:.2f}\n")

    monkeypatch.setattr(module, "ENV_FILE_PATH", str(tmp_path / ".env"))
    monkeypatch.setattr(module.shutil, "which", lambda name: name)
    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module, "get_pipewire_nodes", lambda media_class: [
        (int(stream), {"node.name": names.get(stream, "soloist")}) for stream in state.volumes])
    return state


def use(*steps):
    music = MusicVolume()
    for step in steps:
        step() if callable(step) else getattr(music, step)()
        music._worker.submit(lambda: None).result()  # Wait until it is done


def test_only_the_music_is_turned_down_and_up_again(pipewire):
    use("turn_down", "turn_down", "turn_up", "turn_up")
    assert pipewire.changes == [("7", 0.36), ("7", 0.9)]


@pytest.mark.parametrize("setting, quiet", [("20", 0.18), ("much", 0.36), ("", 0.36), ("-5", 0)])
def test_quiet_volume_can_be_set(pipewire, tmp_path, setting, quiet):
    (tmp_path / ".env").write_text(f"MUSIC_VOLUME_LISTENING={setting}\n")
    use("turn_down", "turn_up")
    assert pipewire.changes == [("7", quiet), ("7", 0.9)]


def test_volume_changed_by_the_user_is_kept(pipewire):
    use("turn_down", lambda: pipewire.volumes.update({"7": 0.5}), "turn_up")
    assert pipewire.volumes["7"] == 0.5


def test_music_that_ended_or_started_meanwhile(pipewire):
    use("turn_down", lambda: (pipewire.volumes.pop("7"), pipewire.volumes.update({"8": 1.0})), "turn_up")
    assert pipewire.changes == [("7", 0.36)] and pipewire.volumes["8"] == 1.0


def test_no_music(pipewire):
    del pipewire.volumes["7"]
    use("turn_down", "turn_up")
    assert pipewire.changes == []


def test_broken_pipewire_does_not_disturb_jarvis(pipewire):
    pipewire.broken = True
    use("turn_down", "turn_up")
    assert pipewire.changes == []


def test_nothing_happens_without_pipewire(pipewire, monkeypatch):
    monkeypatch.setattr(module.shutil, "which", lambda name: None)
    use("turn_down", "turn_up")
    assert pipewire.changes == []
