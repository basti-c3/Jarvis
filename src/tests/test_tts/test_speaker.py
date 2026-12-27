import json
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

import shared.speaker as speaker

DUMP = [
    {"id": 1, "info": None},
    {"info": {"props": {"media.class": "Audio/Source", "node.name": "alsa_input.usb-Anker"}}},
    {"info": {"props": {"media.class": "Audio/Sink", "node.name": "alsa_output.hdmi"}}},
    {"info": {"props": {"media.class": "Audio/Sink", "node.name": "alsa_output.usb-1",
                        "node.description": "Anker PowerConf Analog Stereo"}}},
]


@pytest.fixture
def pipewire(monkeypatch):
    """PipeWire that works. Collects the commands and the sounds played directly."""
    state = SimpleNamespace(commands=[], direct=[], peaks=[], environments=[], play_fails=False)

    def run(command, **kwargs):
        state.commands.append(command)
        if command[0] == "pw-play" and state.play_fails:
            raise subprocess.CalledProcessError(1, command, stderr="no target")
        if command[0] == "pw-play":
            state.peaks.append(np.abs(sf.read(command[-1])[0]).max())
            state.environments.append(kwargs["env"])
        return SimpleNamespace(stdout=json.dumps(DUMP))

    monkeypatch.setattr(speaker, "_pipewire_speaker", None)
    monkeypatch.setattr(speaker.shutil, "which", lambda name: name)
    monkeypatch.setattr(speaker.subprocess, "run", run)
    monkeypatch.setattr(speaker, "get_volume_factor", lambda: 0.5)
    monkeypatch.setattr(speaker, "anker", SimpleNamespace(anker_speaker_device=1, audio_speaker_sample_rate=48000))
    monkeypatch.setattr(speaker, "play_audio_file", lambda path, *args, volume: state.direct.append((path, volume)))
    return state


@pytest.fixture
def sound(tmp_path):
    path = tmp_path / "sound.wav"
    sf.write(path, np.full(100, 0.8), 24000)
    return str(path)


def test_pipewire_plays_on_the_anker(pipewire, sound):
    speaker.play_on_speaker(sound, volume=1)
    assert pipewire.commands[-1][:3] == ["pw-play", "--target", "alsa_output.usb-1"]
    assert pipewire.direct == []


def test_volume_does_not_depend_on_the_music(pipewire, sound):
    speaker.play_on_speaker(sound, volume=1)
    speaker.play_on_speaker(sound, volume=0.3)
    assert pipewire.peaks == pytest.approx([0.4, 0.12], abs=1e-3)  # JARVIS_VOLUME is 50 here
    command = pipewire.commands[-1]
    assert command[command.index("--media-role") + 1] != "Music"
    assert "--volume" not in command
    assert "state.restore-props = false" in pipewire.environments[-1]["PIPEWIRE_PROPS"]


def test_without_pipewire_the_speaker_is_used_directly(pipewire, monkeypatch):
    monkeypatch.setattr(speaker.shutil, "which", lambda name: None)
    speaker.play_on_speaker("yes.wav")
    assert pipewire.direct == [("yes.wav", 0.3)] and pipewire.commands == []


def test_direct_playback_if_pipewire_fails(pipewire, sound):
    pipewire.play_fails = True
    speaker.play_on_speaker(sound)
    assert pipewire.direct == [(sound, 0.3)]
