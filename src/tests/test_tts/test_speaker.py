import json
import subprocess
from types import SimpleNamespace

import pytest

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
    state = SimpleNamespace(commands=[], direct=[], play_fails=False)

    def run(command, **kwargs):
        state.commands.append(command)
        if command[0] == "pw-play" and state.play_fails:
            raise subprocess.CalledProcessError(1, command, stderr="no target")
        return SimpleNamespace(stdout=json.dumps(DUMP))

    monkeypatch.setattr(speaker, "_pipewire_speaker", None)
    monkeypatch.setattr(speaker.shutil, "which", lambda name: name)
    monkeypatch.setattr(speaker.subprocess, "run", run)
    monkeypatch.setattr(speaker, "get_volume_factor", lambda: 0.5)
    monkeypatch.setattr(speaker, "anker", SimpleNamespace(anker_speaker_device=1, audio_speaker_sample_rate=48000))
    monkeypatch.setattr(speaker, "play_audio_file", lambda path, *args, volume: state.direct.append((path, volume)))
    return state


def test_pipewire_plays_on_the_anker(pipewire):
    speaker.play_on_speaker("yes.wav", volume=1)
    assert pipewire.commands[-1] == ["pw-play", "--target", "alsa_output.usb-1", "--volume", "0.500", "yes.wav"]
    assert pipewire.direct == []


def test_without_pipewire_the_speaker_is_used_directly(pipewire, monkeypatch):
    monkeypatch.setattr(speaker.shutil, "which", lambda name: None)
    speaker.play_on_speaker("yes.wav")
    assert pipewire.direct == [("yes.wav", 0.3)] and pipewire.commands == []


def test_direct_playback_if_pipewire_fails(pipewire):
    pipewire.play_fails = True
    speaker.play_on_speaker("yes.wav")
    assert pipewire.direct == [("yes.wav", 0.3)]
