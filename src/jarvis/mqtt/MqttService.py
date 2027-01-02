import re
import threading
from datetime import datetime

from jarvis import replies
from jarvis.commands import BULBS, CLAP_LIGHTS, DEVICES, LIGHT_CHANGES, LIGHT_EFFECTS, LIGHTS, SCENES, Scene
from jarvis.core.appointments import Appointments
from jarvis.core.daylight import is_dark
from jarvis.core.morning_report import MorningReport, get_greeting
from jarvis.core.music_volume import music_volume
from jarvis.core.news_report import NewsReport
from jarvis.Jarvis import jarvis
from jarvis.mqtt.MqttBulb import MqttBulb
from jarvis.mqtt.MqttDevice import MqttDevice
from jarvis.mqtt.MqttError import MqttError
from jarvis.mqtt.mqtt_utils import report_mqtt_error
from jarvis.spotify.SpotifyService import spotify_service
from shared.utils import Warn


def _is_said(trigger, command_str, switch_state):
    if isinstance(trigger, tuple):  # For example ("light", "on")
        word, state = trigger
        return word in command_str and switch_state == state
    return trigger in command_str


NUMBERS = {word: number for number, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen".split())}
NUMBERS.update({word: 10 * number for number, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety hundred".split(), 2)})


def get_percent(command_str):
    """'lights to twenty five percent' --> 25. None without a percentage."""
    words = re.findall(r"\w+", command_str.replace("%", " percent"))
    if "percent" not in words:
        return None
    before = words[:words.index("percent")]
    if before and before[-1].isdigit():
        return min(int(before[-1]), 100)
    if not before or before[-1] not in NUMBERS:
        return None
    number = NUMBERS[before[-1]]
    if number < 10 and len(before) > 1 and 20 <= NUMBERS.get(before[-2], 0) <= 90:
        number += NUMBERS[before[-2]]
    return number


REPORTS = {"weather": MorningReport, "news": NewsReport, "calendar": Appointments}


class MqttService:
    """Switches the devices and scenes of jarvis/commands.py."""

    def __init__(self):
        self.devices = {name: (MqttBulb if device.is_bulb else MqttDevice)(device.topic)
                        for name, device in DEVICES.items()}

    def execute(self, command_str, switch_state):
        """Executes the command if it is about a device or a scene. Returns whether it is."""
        action = self.find_action(command_str, switch_state)
        if action is None:
            return False
        action()
        return True

    def find_action(self, command_str, switch_state):
        """A function that executes the command, or None if it is not about a device or a scene."""
        for name, device in DEVICES.items():
            if any(word in command_str for word in device.say):
                return lambda: self._run(lambda: self._switch_device(name, switch_state), replies.DEVICE, needs=(name,))
        change = next((change for change in LIGHT_CHANGES
                       if any(re.search(rf"\b{word}\b", command_str) for word in change.say)), None)
        if re.search(r"\boff\b", command_str) and not any(word in command_str for word in LIGHT_EFFECTS):
            change = None  # "Turn off the red light"
        percent = get_percent(command_str)
        if percent is not None and not re.search(r"\b(volume|music)\b", command_str):
            color = [step for step in change.send if not step[0].startswith("Dimmer")] if change else []
            return lambda: self._run(lambda: self._send_to_bulbs(color + [("Dimmer", percent)]),
                                     replies.BRIGHTNESS, needs=BULBS, percent=percent)
        if change:
            return lambda: self._run(lambda: self._send_to_bulbs(change.send), change.answer, needs=BULBS)
        for scene in SCENES:
            if any(_is_said(trigger, command_str, switch_state) for trigger in scene.say):
                return lambda: self._run_scene(scene)
        return None

    def toggle_lights(self):
        """For clapping. Without an answer, as you see what happens. Returns whether they are on now."""
        if self.are_clap_lights_on():
            scene = Scene(say=(), answer=(), off=CLAP_LIGHTS)
        else:
            scene = Scene(say=(), answer=(), on=CLAP_LIGHTS)
        self._run(lambda: self._set_scene(scene), None, needs=CLAP_LIGHTS if scene.on else ())
        return bool(scene.on)

    def are_clap_lights_on(self):
        return any(self.devices[name].is_on and not self.devices[name].is_offline for name in CLAP_LIGHTS)

    def is_any_light_on(self):
        return any(self.devices[name].is_on and not self.devices[name].is_offline for name in LIGHTS)

    def turn_off_lights(self, answer):
        self._run(lambda: self._set_scene(Scene(say=(), answer=answer, off=LIGHTS)), answer, needs=())

    def _run_scene(self, scene):
        report = REPORTS[scene.report]() if scene.report else None
        answer = scene.answer or get_greeting(datetime.now().hour)
        if scene.stops_music:  # At the same time, as finding the player can take a while
            threading.Thread(target=spotify_service.pause_silently, daemon=True).start()
        if scene.only_if_dark and not is_dark():
            jarvis.say(answer)
        else:
            # What is offline is usually off anyway, so then it only matters if nothing at all can be reached
            everything_offline = all(self.devices[name].is_offline for name in scene.off)
            self._run(lambda: self._set_scene(scene), answer,
                      needs=scene.on or (scene.off if everything_offline else ()))
        if report:
            report.say()
        if scene.music:
            self._play_music(scene)

    def _run(self, action, answer, needs, **values):
        """Says the answer, or which of the needed devices are offline. The others are switched anyway."""
        try:
            action()
        except MqttError as error:
            report_mqtt_error(error)
            return
        offline = [name for name in needs if self.devices[name].is_offline]
        if offline:
            self._say_offline(offline)
        elif answer:
            jarvis.say(answer, **values)

    @staticmethod
    def _say_offline(names):
        Warn(f"Mqtt: Offline: {', '.join(names)}")
        if set(BULBS) <= set(names) <= set(LIGHTS):
            jarvis.say(replies.LIGHTS_OFFLINE)
            return
        *others, last = [name if DEVICES[name].is_bulb else f"the {DEVICES[name].spoken_name or name}" for name in names]
        jarvis.say(replies.DEVICE_OFFLINE, name=f"{', '.join(others)} and {last}" if others else last)

    @staticmethod
    def _play_music(scene):
        def set_volume():
            if scene.music_volume is not None:
                print(f"Music volume of the scene: {music_volume.change(lambda volume: scene.music_volume)}")

        set_volume()  # Before the music starts, so that it is not too loud
        try:
            spotify_service.play_link(scene.music)
        finally:
            set_volume()  # Starting the music can change the volume of the player

    def _switch_device(self, name, switch_state):
        device = self.devices[name]
        {"on": device.turn_on, "off": device.turn_off, None: device.toggle}[switch_state]()

    def _send_to_bulbs(self, commands):
        for number, name in enumerate(BULBS):
            start = number * 256 // len(BULBS)  # Of an effect, so that the bulbs have different colors
            for command, value in commands:
                self.devices[name].send_command(command, str(value).format(start=start))

    def _set_scene(self, scene):
        for name in scene.off:
            self.devices[name].turn_off()
        for name in scene.on:
            device = self.devices[name]
            if isinstance(device, MqttBulb):
                device.set_light(scene.brightness, scene.warmth)  # Before turning on, so that it is never too bright
            device.turn_on()


mqtt_service = MqttService()
