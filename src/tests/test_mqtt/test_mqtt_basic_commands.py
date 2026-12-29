import pytest

from jarvis.commands import BULBS, DEVICE_ANSWER, DEVICES, LIGHTS, SCENES
from jarvis.core.process_command import process_command
from jarvis.mqtt.MqttDevice import MqttDevice

MORNING = {"bulb_1": "ON", "bulb_2": "ON", "bulb_3": "ON", "plug_lichterkette_1": "OFF", "plug_lampe_2": "OFF"}
NIGHT = {topic: "OFF" for topic in MORNING}
COZY = {"bulb_1": "OFF", "bulb_2": "OFF", "bulb_3": "OFF", "plug_lichterkette_1": "ON", "plug_lampe_2": "ON"}


@pytest.fixture
def switched(monkeypatch):
    """The last state sent to each device."""
    states = {}

    def send_command(device, command, payload):
        if command == "POWER":
            states[device.topic] = payload

    monkeypatch.setattr(MqttDevice, "send_command", send_command)
    return states


@pytest.mark.parametrize(
    "command, expected, answer",
    [
        ("Jarvis, good Morning", MORNING, "Turning on the lights. Good morning, Sir!"),
        ("Jarvis, good night", NIGHT, "Turning off the lights. Good night, Sir!"),
        ("turn on the lights", MORNING, "Turning on the lights. Good morning, Sir!"),
        ("turn the lights off", NIGHT, "Turning off the lights. Good night, Sir!"),
        ("turn off the lights in one minute", NIGHT, "Turning off the lights. Good night, Sir!"),
        ("turn off the light on the balcony", NIGHT, "Turning off the lights. Good night, Sir!"),
        ("make it cozy", COZY, "Enjoy a comfortable evening!"),
        ("kitchen on", {"plug_kueche_4": "ON"}, DEVICE_ANSWER),
        ("turn off the kitchen, someone left", {"plug_kueche_4": "OFF"}, DEVICE_ANSWER),
        ("kitchen", {"plug_kueche_4": "TOGGLE"}, DEVICE_ANSWER),
    ]
)
def test_command_switches_the_right_devices(switched, spoken, command, expected, answer):
    process_command(command)
    assert switched == expected
    assert spoken == [answer]


@pytest.mark.parametrize("command", ["what time is it", "lights"])
def test_unknown_command_is_answered(switched, spoken, command):
    process_command(command)
    assert switched == {}
    assert spoken == ["Sorry Sir, I did not get that, would you mind repeating that, please?"]


def test_empty_command_is_ignored(switched, spoken):
    process_command("")
    assert spoken == [] and switched == {}


def test_list_has_no_mistakes():
    """Finds typos in commands.py before Jarvis does."""
    for scene in SCENES:
        assert set(scene.on + scene.off) <= set(DEVICES), scene.say
        assert not set(scene.on) & set(scene.off), scene.say
    assert set(BULBS) <= set(LIGHTS)
    assert len({device.topic for device in DEVICES.values()}) == len(DEVICES)
