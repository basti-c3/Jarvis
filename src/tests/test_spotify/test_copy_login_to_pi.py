import subprocess
import sys

import pytest
from dotenv import dotenv_values

import jarvis.spotify.copy_login_to_pi as copy_module
from jarvis.spotify.copy_login_to_pi import copy_login_to_pi

real_run = subprocess.run


@pytest.fixture
def pi(tmp_path, monkeypatch):
    """A folder that plays the Pi. Instead of using ssh, the script for the Pi is executed on this computer."""
    jarvis_dir = tmp_path / "pi" / "Jarvis"
    (jarvis_dir / "src" / "jarvis").mkdir(parents=True)
    env_file = tmp_path / ".env"
    env_file.write_text("SPOTIFY_REFRESH_TOKEN='new'\n")
    monkeypatch.setattr(copy_module, "ENV_FILE_PATH", str(env_file))
    commands = []

    def run(command, input):
        commands.append(command)
        return real_run([sys.executable, "-"], input=input)

    monkeypatch.setattr(copy_module.subprocess, "run", run)

    def answer(*answers):
        answers = list(answers)
        monkeypatch.setattr("builtins.input", lambda text: answers.pop(0))

    return jarvis_dir, commands, answer


def test_token_is_replaced_and_the_rest_kept(pi):
    jarvis_dir, commands, answer = pi
    (jarvis_dir / ".env").write_text("# lights\nMQTT_USER=me\nSPOTIFY_REFRESH_TOKEN=old\nMQTT_PORT=1883")
    answer("basti", "", str(jarvis_dir))
    assert copy_login_to_pi() is True
    assert dotenv_values(jarvis_dir / ".env") == {
        "MQTT_USER": "me", "MQTT_PORT": "1883", "SPOTIFY_REFRESH_TOKEN": "new"}
    assert "# lights" in (jarvis_dir / ".env").read_text()
    assert [path.name for path in jarvis_dir.iterdir() if path.is_file()] == [".env"]
    assert "basti@jarvis.local" in commands[0]
    assert not any("new" in argument for argument in commands[0])  # Visible to others on the Pi


def test_pi_is_asked_for_only_once(pi):
    jarvis_dir, commands, answer = pi
    answer("basti", "", str(jarvis_dir))
    assert copy_login_to_pi() is True
    answer()  # Any further question fails
    assert copy_login_to_pi() is True


def test_wrong_folder_is_reported(pi, tmp_path):
    _, _, answer = pi
    answer("basti", "", str(tmp_path / "elsewhere"))
    assert copy_login_to_pi() is False


def test_skipping_the_pi(pi):
    _, commands, answer = pi
    answer("")
    assert copy_login_to_pi() is None
    assert commands == []
