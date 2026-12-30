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


@pytest.fixture(autouse=True)
def reports(monkeypatch):
    """The reports that were given. It is dark outside, unless a test changes that."""
    calls = []
    for name in mqtt_module.REPORTS:
        monkeypatch.setitem(mqtt_module.REPORTS, name, lambda name=name: SimpleNamespace(say=lambda: calls.append(name)))
    monkeypatch.setattr(mqtt_module, "is_dark", lambda: True)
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


def test_good_morning_in_the_dark(monkeypatch, reports):
    sent = []
    monkeypatch.setattr(MqttDevice, "send_command", lambda device, command, payload: sent.append((command, payload)))
    process_command("good morning")
    assert ("Dimmer", "60") in sent and ("POWER", "ON") in sent
    assert reports == ["weather"]


def test_good_morning_when_it_is_light(switched, spoken, reports, monkeypatch):
    monkeypatch.setattr(mqtt_module, "is_dark", lambda: False)
    process_command("good morning")
    assert switched == {}
    assert spoken.is_one_of(replies.GOOD_MORNING)
    assert reports == ["weather"]


@pytest.mark.parametrize("command", ["report", "give me a report", "morning report", "good morning report please"])
def test_report_without_lights(switched, spoken, reports, command):
    process_command(command)
    assert switched == {}  # Although it is dark
    assert len(spoken) == 1 and "good" in spoken[0].lower()
    assert reports == ["weather"]


@pytest.mark.parametrize("command", ["news report", "give me the news", "read me the news", "read the news"])
def test_news_report(switched, spoken, reports, command):
    process_command(command)
    assert switched == {}
    assert spoken.is_one_of(replies.NEWS)
    assert reports == ["news"]


@pytest.mark.parametrize("command", ["calendar", "read me my calendar", "read my calendar", "read the calendar", "what is in my calendar today", "my appointments",
                                     "calendar report", "what is on my schedule"])
def test_calendar(switched, spoken, reports, command):
    process_command(command)
    assert switched == {}
    assert spoken.is_one_of(replies.CALENDAR)
    assert reports == ["calendar"]


def test_other_scenes_have_no_report(switched, reports, monkeypatch):
    monkeypatch.setattr(mqtt_module, "is_dark", lambda: False)
    process_command("turn on the lights")
    assert switched == MORNING and reports == []


def test_home_protocol(switched, spoken, played):
    process_command("jarvis home protocol")
    assert switched == MORNING
    assert played == ["https://open.spotify.com/playlist/37i9dQZF1EP6YuccBxUcC1"]
    assert spoken.is_one_of(replies.HOME_PROTOCOL)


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
        ("stop the disco", [("Scheme", "0"), ("CT", "380")]),
        ("turn off the disco", [("Scheme", "0"), ("CT", "380")]),
        ("disco off", [("Scheme", "0"), ("CT", "380")]),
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
    assert values["Dimmer"] == "100" and values["CT"] == "380" and values["Scheme"] == "0"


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
    assert process_command(command)  # Listens again
    assert switched == {}
    assert len(spoken) == 2 and spoken[0] in replies.NOT_UNDERSTOOD and spoken[1] in replies.ASK_AGAIN


def test_asks_only_once_to_repeat_the_command(switched, spoken):
    assert not process_command("what time is it", is_repetition=True)
    assert spoken.is_one_of(replies.NOT_UNDERSTOOD)


@pytest.mark.parametrize("command", ["", "turn on the lights", "volume to ten percent"])
def test_does_not_listen_again_after_other_commands(switched, command):
    assert not process_command(command)


@pytest.mark.parametrize("states, offline, expected", [
    ((False, False, False), (), "ON"), ((None, None, None), (), "ON"),
    ((True, True, True), (), "OFF"), ((False, True, False), (), "OFF"),  # Never on and off at the same time
    ((True, False, False), (0,), "ON")])  # Has no power, so it is dark
def test_clapping_switches_the_bulbs(switched, spoken, monkeypatch, states, offline, expected):
    for number, (name, is_on) in enumerate(zip(BULBS, states)):
        device = mqtt_module.mqtt_service.devices[name]
        monkeypatch.setattr(device, "is_on", is_on)
        monkeypatch.setattr(device, "is_offline", number in offline)
    assert mqtt_module.mqtt_service.toggle_lights() == (expected == "ON")
    assert switched == {DEVICES[name].topic: expected for name in BULBS}
    assert len(spoken) == len(offline)  # Only says something if a bulb cannot be reached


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
    assert all(scene.report in (None, *mqtt_module.REPORTS) for scene in SCENES)
    assert all(change.answer and change.send for change in LIGHT_CHANGES)
    assert set(BULBS) <= set(LIGHTS)
    assert len({device.topic for device in DEVICES.values()}) == len(DEVICES)


@pytest.fixture
def offline(monkeypatch):
    def set_offline(*names):
        for name in names:
            monkeypatch.setattr(mqtt_module.mqtt_service.devices[name], "is_offline", True)
    return set_offline


@pytest.mark.parametrize("command", ["turn on the lights", "good morning", "red light", "lights to thirty percent", "disco"])
def test_says_that_all_bulbs_are_offline(switched, spoken, offline, command):
    offline(*BULBS)
    process_command(command)
    assert len(spoken) == 1 and spoken.is_one_of(replies.LIGHTS_OFFLINE)


@pytest.mark.parametrize(
    "command, names, spoken_names",
    [
        ("kitchen on", ["kitchen"], "the kitchen socket"),
        ("turn off the kitchen", ["kitchen"], "the kitchen socket"),
        ("turn on the tv", ["tv"], "the TV socket"),
        ("turn off the power", ["tv"], "the TV socket"),
        ("make it cozy", ["lamp"], "the lamp"),
        ("make it cozy", ["fairy lights", "lamp"], "the fairy lights and the lamp"),
        ("turn on the lights", ["bulb 2"], "bulb 2"),
    ]
)
def test_says_which_device_is_offline(switched, spoken, offline, command, names, spoken_names):
    offline(*names)
    process_command(command)
    assert len(spoken) == 1
    assert spoken[0] in [reply.format(name=spoken_names) for reply in replies.DEVICE_OFFLINE]


def test_other_devices_are_switched_when_one_is_offline(switched, spoken, offline, played):
    offline("lamp")
    process_command("make it cozy")
    assert switched == COZY
    assert len(played) == 1


@pytest.mark.parametrize("command, answer", [("good night", replies.GOOD_NIGHT), ("lights off", replies.LIGHTS_OFF),
                                             ("make it cozy", replies.COZY), ("goodbye", replies.GOODBYE)])
def test_bulbs_without_power_do_not_matter_when_turning_off(switched, spoken, offline, command, answer):
    offline(*BULBS)
    process_command(command)
    assert spoken.is_one_of(answer)


def test_nothing_to_turn_off_can_be_reached(switched, spoken, offline):
    offline(*LIGHTS)
    process_command("turn off the lights")
    assert spoken.is_one_of(replies.LIGHTS_OFFLINE)
