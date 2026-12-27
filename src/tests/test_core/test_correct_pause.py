import pytest

from jarvis.core.process_command import correct_pause


@pytest.mark.parametrize("command", ["play past lives", "past lives", "pass me the salt", "skip this song"])
def test_other_commands_stay_the_same(command):
    assert correct_pause(command) == command
