import pytest

import jarvis.core.process_command as module
from jarvis.core.process_command import get_volume_change, process_command


@pytest.mark.parametrize(
    "command, new_volume",
    [
        ("louder", 30), ("make the music louder", 30), ("turn up the music", 30), ("turn the music up", 30),
        ("turn it up", 30), ("volume up", 30), ("increase the volume", 30), ("play louder", 30), ("the music is too quiet", 30),
        ("make the music ten percent louder", 30),
        ("quieter", 13), ("make the music softer", 13), ("turned down the music", 13), ("turn the volume down", 13),
        ("turn it down", 13), ("volume down", 13), ("load the volume", 13), ("the music is too loud", 13),
        ("volume to fifty percent", 50), ("said the volume to thirty five percent", 35), ("music to zero percent", 0),
        ("turn the music down to ten percent", 10), ("full volume", 100), ("at your service louder", 30),
    ]
)
def test_volume_commands(command, new_volume):
    assert round(get_volume_change(command)(20)) == new_volume


@pytest.mark.parametrize("command", [
    "turn down the lights", "turned up the light", "likes to thirty percent", "lights to fifty percent", "thirty percent",
    "speak louder", "your volume to fifty percent", "play louder than words", "play turn it up", "play music", "pause the music",
    "stop the music it is too loud", "turn on the lights", "kitchen", "cloud", "make the lights darker"])
def test_not_about_the_music_volume(command):
    assert get_volume_change(command) is None


def test_steps_stay_in_range():
    louder, quieter = get_volume_change("louder"), get_volume_change("quieter")
    volume = 100
    for _ in range(20):
        volume = round(quieter(volume))
    assert volume == 1
    assert round(louder(volume)) > volume and round(louder(0)) > 0
    assert round(quieter(0)) == 0


@pytest.mark.parametrize("changed, answer", [(30, "The music is now at 30 percent."),
                                             (None, "Sorry Sir, I could not change the volume of the music.")])
def test_answer(monkeypatch, changed, answer):
    spoken = []
    monkeypatch.setattr(module.jarvis, "say", spoken.append)
    monkeypatch.setattr(module.music_volume, "change", lambda get_new_volume: changed)
    process_command("make the music louder")
    assert spoken == [answer]
