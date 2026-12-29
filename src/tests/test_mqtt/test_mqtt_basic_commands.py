from types import SimpleNamespace

import pytest

import jarvis.mqtt.MqttService as mqtt_module
from jarvis import replies
from jarvis.commands import BULBS, DEVICES, LIGHT_CHANGES, LIGHTS, SCENES
from jarvis.core.process_command import process_command
from jarvis.mqtt.MqttDevice import MqttDevice
from jarvis.mqtt.MqttService import get_percent
from jarvis.spotify.SpotifyService import SpotifyService

MORNING = {"bulb_1": "ON", "bulb_2": "ON", "bulb_3": "ON", "plug_lichterkette_1": "OFF", "plug_lampe_2": "OFF"}
LIGHTS_OFF = {topic: "OFF" for topic in MORNING}
NIGHT = {**LIGHTS_OFF, "plug_fernseher_3": "OFF"}  # Everything except the kitchen
BULBS_ON = {DEVICES[name].topic: "ON" for name in BULBS}
GOODBYE = {device.topic: "OFF" for device in DEVICES.values()}
POWER_ON, POWER_OFF = {"plug_fernseher_3": "ON"}, {"plug_fernseher_3": "OFF"}
COZY = {"bulb_1": "OFF", "bulb_2": "OFF", "bulb_3": "OFF", "plug_lichterkette_1": "ON", "plug_lampe_2": "ON"}


@pytest.fixture(autouse=True)
def played(monkeypatch):
    """The music started by a scene. Always active, so that no test plays real music."""
    links = []
    monkeypatch.setattr(SpotifyService, "play_link", lambda self, link: links.append(link))
    return links


@pytest.fixture(autouse=True)
def paused(monkeypatch):
    """Whether a scene paused the music. Always active, so that no test pauses real music."""
    calls = []
    monkeypatch.setattr(SpotifyService, "pause_silently", lambda self: calls.append(True))
    monkeypatch.setattr(mqtt_module.threading, "Thread",
                        lambda target, daemon: SimpleNamespace(start=target))  # At once instead of at the same time
    return calls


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
        ("Jarvis, good Morning", MORNING, replies.GOOD_MORNING),
        ("Jarvis, good night", NIGHT, replies.GOOD_NIGHT),
        ("goodnight", NIGHT, replies.GOOD_NIGHT),
        ("jarvis goodbye", GOODBYE, replies.GOODBYE),
        ("good bye", GOODBYE, replies.GOODBYE),
        ("turn on the lights", MORNING, replies.LIGHTS_ON),
        ("turn the lights off", LIGHTS_OFF, replies.LIGHTS_OFF),
        ("turn off the lights in one minute", LIGHTS_OFF, replies.LIGHTS_OFF),
        ("turn off the light on the balcony", LIGHTS_OFF, replies.LIGHTS_OFF),
        ("make it cozy", COZY, replies.COZY),
        ("lumos", BULBS_ON, replies.LUMOS),
        ("jarvis rumors", BULBS_ON, replies.LUMOS),
        ("jarvis lou most", BULBS_ON, replies.LUMOS),
        ("turn on power", POWER_ON, replies.POWER_ON),
        ("i need power", POWER_ON, replies.POWER_ON),
        ("turn on the workstation", POWER_ON, replies.POWER_ON),
        ("turn on the tv", POWER_ON, replies.POWER_ON),
        ("television", POWER_ON, replies.POWER_ON),
        ("turn off the tv", POWER_OFF, replies.POWER_OFF),
        ("workstation off", POWER_OFF, replies.POWER_OFF),
        ("good night turn off the power", NIGHT, replies.GOOD_NIGHT),
        ("kitchen on", {"plug_kueche_4": "ON"}, replies.DEVICE),
        ("turn off the kitchen, someone left", {"plug_kueche_4": "OFF"}, replies.DEVICE),
        ("kitchen", {"plug_kueche_4": "TOGGLE"}, replies.DEVICE),
    ]
)
def test_command_switches_the_right_devices(switched, spoken, played, paused, command, expected, answer):
    process_command(command)
    assert len(played) == (1 if expected is COZY else 0)
    assert len(paused) == (1 if expected in (NIGHT, GOODBYE) else 0)
    assert switched == expected
    assert spoken.is_one_of(answer)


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
        ("make the lights warmer", [("Scheme", "0")] + [("CT", "+")] * 3),
        ("make the lights cooler", [("Scheme", "0")] + [("CT", "-")] * 3),
        ("warm light", [("Scheme", "0"), ("CT", "500")]),
        ("this cold light", [("Scheme", "0"), ("CT", "153")]),
        ("make a chill", [("Dimmer", "20"), ("Scheme", "0"), ("CT", "450"), ("POWER", "ON")]),
        ("turn on the bulbs neutral", [("Scheme", "0"), ("CT", "327")]),
        ("red light", [("Color2", "#FF0000")]),
        ("turn the lights read", [("Color2", "#FF0000")]),
        ("greenlight", [("Color2", "#00FF00")]),
        ("make the light's yellow", [("Color2", "#FFB000")]),
        ("make the lights paint", [("Color2", "#FF2080")]),
        ("turn on the lights blue", [("Color2", "#0000FF")]),
        ("blue light at thirty percent", [("Color2", "#0000FF"), ("Dimmer", "30")]),
        ("dim the lights to forty percent", [("Dimmer", "40")]),
        ("disco mode", [("Color1", "#FF0000"), ("Speed", "1"), ("Scheme", "4,0")]),
        ("time to party", [("Color1", "#FF0000"), ("Speed", "1"), ("Scheme", "4,0")]),
        ("stop the disco", [("Scheme", "0"), ("CT", "327")]),
        ("turn off the disco", [("Scheme", "0"), ("CT", "327")]),
        ("disco off", [("Scheme", "0"), ("CT", "327")]),
    ]
)
def test_brightness_and_warmth(sent, spoken, command, expected):
    process_command(command)
    assert sent == expected
    assert len(spoken) == 1 and spoken[0] not in replies.NOT_UNDERSTOOD


@pytest.mark.parametrize("command", ["turn off the red light", "turn the warm light off"])
def test_colored_light_can_be_turned_off(monkeypatch, command):
    sent = []
    monkeypatch.setattr(MqttDevice, "send_command", lambda device, command, payload: sent.append((command, payload)))
    process_command(command)
    assert set(sent) == {("POWER", "OFF")} and len(sent) == len(LIGHTS)


def test_bulbs_have_different_colors_in_the_disco(monkeypatch):
    starts = []
    monkeypatch.setattr(MqttDevice, "send_command", lambda device, command, payload:
                        starts.append(payload) if command == "Scheme" else None)
    process_command("disco")
    assert len(starts) == len(set(starts)) == len(BULBS)


@pytest.mark.parametrize("command, method", [("play disco music", "play_playlist"), ("play disco inferno", "play_track"),
                                             ("play rumors", "play_track"),
                                             ("stop", "stop_playing"), ("stop the music", "stop_playing")])
def test_music_commands_do_not_change_the_light(sent, monkeypatch, command, method):
    called = []
    monkeypatch.setattr(SpotifyService, method, lambda self, *args, **kwargs: called.append(method))
    process_command(command)
    assert called == [method] and sent == []


@pytest.mark.parametrize("error", [None, ConnectionError("no internet")])
def test_cozy_music_is_quiet(switched, monkeypatch, error):
    events = []

    def play_link(self, link):
        events.append("music")
        if error:
            raise error

    monkeypatch.setattr(mqtt_module.music_volume, "change", lambda get_new_volume: events.append(get_new_volume(80)))
    monkeypatch.setattr(SpotifyService, "play_link", play_link)
    if error:
        with pytest.raises(ConnectionError):
            process_command("make it cozy")
    else:
        process_command("make it cozy")
    assert events == [40, "music", 40]


def test_normal_light_after_a_dark_one(switched, monkeypatch):
    values = {}
    monkeypatch.setattr(MqttDevice, "send_command", lambda device, command, payload: values.update({command: payload}))
    process_command("turn on the lights")
    assert values["Dimmer"] == "100" and values["CT"] == "327" and values["Scheme"] == "0"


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
    assert spoken.is_one_of(replies.NOT_UNDERSTOOD)


def test_empty_command_is_ignored(switched, spoken):
    process_command("")
    assert spoken == [] and switched == {}


def test_list_has_no_mistakes():
    """Finds typos in commands.py before Jarvis does."""
    for scene in SCENES:
        assert set(scene.on + scene.off) <= set(DEVICES), scene.say
        assert not set(scene.on) & set(scene.off), scene.say
        assert scene.music is None or scene.music.startswith("https://open.spotify.com/"), scene.say
        assert scene.music_volume is None or 0 <= scene.music_volume <= 100, scene.say
        assert 1 <= scene.brightness <= 100 and 153 <= scene.warmth <= 500, scene.say
    assert all(change.answer and change.send for change in LIGHT_CHANGES)
    assert set(BULBS) <= set(LIGHTS)
    assert len({device.topic for device in DEVICES.values()}) == len(DEVICES)
