from unittest.mock import patch

import pytest

from jarvis.core.process_command import process_command
from jarvis.mqtt.MqttService import MqttService


class TestMqttBasicCommand:
    """Pytest-style tests for MqttCommand basic commands."""

    @pytest.mark.parametrize(
        "command, expected_method",
        [
            ("Jarvis, good Morning", "turn_on_lights"),
            ("Jarvis, good night", "turn_off_lights"),
            ("turn on the lights", "turn_on_lights"),
            ("turn the lights off", "turn_off_lights"),
            ("turn off the lights in one minute", "turn_off_lights"),
            ("turn off the light on the balcony", "turn_off_lights"),
            ("make it cozy", "make_it_cozy"),
            ("kitchen on", "turn_kitchen_plug_on"),
            ("turn off the kitchen, someone left", "turn_kitchen_plug_off"),
            ("kitchen", "kitchen_plug_toggle"),
        ]
    )
    def test_command_is_routed(self, command, expected_method):
        with patch.object(MqttService, expected_method) as mock_method:
            process_command(command)
            mock_method.assert_called_once_with()

    def test_unknown_command_is_answered(self, spoken):
        process_command("what time is it")
        assert spoken == ["Sorry Sir, I did not get that, would you mind repeating that, please?"]

    def test_empty_command_is_ignored(self, spoken):
        process_command("")
        assert spoken == []
