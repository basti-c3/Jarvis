from jarvis.commands import DEVICE_ANSWER, DEVICES, SCENES
from jarvis.Jarvis import jarvis
from jarvis.mqtt.MqttBulb import MqttBulb
from jarvis.mqtt.MqttDevice import MqttDevice
from jarvis.mqtt.MqttError import MqttError
from jarvis.mqtt.mqtt_utils import report_mqtt_error


def _is_said(trigger, command_str, switch_state):
    if isinstance(trigger, tuple):  # For example ("light", "on")
        word, state = trigger
        return word in command_str and switch_state == state
    return trigger in command_str


class MqttService:
    """Switches the devices and scenes of jarvis/commands.py."""

    def __init__(self):
        self.devices = {name: (MqttBulb if device.is_bulb else MqttDevice)(device.topic)
                        for name, device in DEVICES.items()}

    def execute(self, command_str, switch_state):
        """Executes the command if it is about a device or a scene. Returns whether it is."""
        for name, device in DEVICES.items():
            if any(word in command_str for word in device.say):
                self._run(lambda: self._switch_device(name, switch_state), DEVICE_ANSWER)
                return True
        for scene in SCENES:
            if any(_is_said(trigger, command_str, switch_state) for trigger in scene.say):
                self._run(lambda: self._set_scene(scene), scene.answer)
                return True
        return False

    @staticmethod
    def _run(action, answer):
        try:
            action()
        except MqttError as error:
            report_mqtt_error(error)
        else:
            jarvis.say(answer)

    def _switch_device(self, name, switch_state):
        device = self.devices[name]
        {"on": device.turn_on, "off": device.turn_off, None: device.toggle}[switch_state]()

    def _set_scene(self, scene):
        for name in scene.off:
            self.devices[name].turn_off()
        for name in scene.on:
            device = self.devices[name]
            device.turn_on()
            if isinstance(device, MqttBulb):
                device.lights_to_normal()


mqtt_service = MqttService()
