import pytest

from jarvis.commands import BULBS, DEVICE_ANSWER, DEVICES, LIGHT_CHANGES, LIGHTS, SCENES
from jarvis.core.process_command import process_command
from jarvis.mqtt.MqttDevice import MqttDevice
from jarvis.mqtt.MqttService import get_percent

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


@pytest.fixture
def sent(monkeypatch):
    """Everything sent to the first bulb. Nothing may be sent to other devices than the bulbs."""
    commands = []

    def send_command(device, command, payload):
        assert device.topic.startswith("bulb_")
        if device.topic == "bulb_1":
            commands.append((command, payload))

    monkeypatch.setattr(MqttDevice, "send_command", send_command)
    return commands


@pytest.mark.parametrize(
    "command, expected",
    [
        ("likes to thirty percent", [("Dimmer", "30")]),
        ("turn on the lights to twenty five percent", [("Dimmer", "25")]),
        ("make the lights brighter", [("DimmerStep", "25"), ("Dimmer", "+")]),
        ("make the lights docker", [("DimmerStep", "25"), ("Dimmer", "-")]),
        ("dim the lights", [("Dimmer", "30")]),
        ("turned down the lights", [("Dimmer", "30")]),
        ("make the lights warmer", [("CT", "+")] * 3),
        ("make the lights cooler", [("CT", "-")] * 3),
        ("warm light", [("CT", "500")]),
        ("this cold light", [("CT", "153")]),
        ("make a chill", [("CT", "450"), ("Dimmer", "20"), ("POWER", "ON")]),
        ("turn on the bulbs neutral", [("CT", "327")]),
    ]
)
def test_brightness_and_warmth(sent, spoken, command, expected):
    process_command(command)
    assert sent == expected
    assert len(spoken) == 1 and not spoken[0].startswith("Sorry")


def test_normal_light_after_a_dark_one(switched, monkeypatch):
    values = {}
    monkeypatch.setattr(MqttDevice, "send_command", lambda device, command, payload: values.update({command: payload}))
    process_command("turn on the lights")
    assert values["Dimmer"] == "100" and values["CT"] == "327"


@pytest.mark.parametrize(
    "command, expected",
    [("fifty percent", 50), ("ninety nine percent", 99), ("one hundred percent", 100), ("a hundred percent", 100),
     ("five percent", 5), ("30%", 30), ("250 percent", 100), ("zero percent", 0), ("some percent", None), ("percent", None),
     ("thirty", None)]
)
def test_percent(command, expected):
    assert get_percent(command) == expected


@pytest.mark.parametrize("command", ["volume to fifty percent", "music at ten percent"])
def test_other_percentages_do_not_change_the_light(sent, command):
    process_command(command)
    assert sent == []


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
        assert 1 <= scene.brightness <= 100 and 153 <= scene.warmth <= 500, scene.say
    assert all(change.answer and change.send for change in LIGHT_CHANGES)
    assert set(BULBS) <= set(LIGHTS)
    assert len({device.topic for device in DEVICES.values()}) == len(DEVICES)
