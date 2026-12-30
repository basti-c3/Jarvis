import traceback

from paho.mqtt.client import Client, MQTT_ERR_SUCCESS

from jarvis.mqtt.MqttError import MqttError
from jarvis.mqtt.mqtt_utils import *
from shared.utils import Warn


class MqttDevice:
    client: Client
    topic: str

    def __init__(self, client_id):
        self.topic = client_id
        self.is_offline = False  # Until the broker says otherwise
        self.is_on = None  # Until the device says it. It also does that if something else switches it
        self._connect_failure_reported = False
        self.client = Client(client_id=client_id)
        self.client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
        self.client.on_connect = self._on_mqtt_connect
        self.client.on_connect_fail = self._on_mqtt_connect_fail
        self.client.on_disconnect = self._on_mqtt_disconnect
        self.client.on_message = self._on_mqtt_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        try:
            # Connects in the background and keeps retrying, so the broker may start later than Jarvis or restart
            self.client.connect_async(MQTT_BROKER, MQTT_PORT, 60)
            self.client.loop_start()
        except Exception as error:  # E.g. no broker configured
            Warn(f"Mqtt: Cannot connect {self.topic}: {error}")
            Warn(traceback.format_exc())

    # Mqtt Connect callback
    def _on_mqtt_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self._connect_failure_reported = False
            print(f"Connected {self.topic} to MQTT Broker!")
            self.is_offline = False
            client.subscribe(self._power_topic)
            client.subscribe(self._status_topic)  # The broker sends the last status at once
        else:
            Warn(f"Failed to connect, return code {rc}")

    def _on_mqtt_connect_fail(self, client, userdata):
        if not self._connect_failure_reported:  # Report once, not at every retry
            self._connect_failure_reported = True
            Warn(f"Mqtt: Broker not reachable for {self.topic}, retrying in the background.")

    def _on_mqtt_disconnect(self, client, userdata, rc):
        if rc != 0:
            Warn(f"Mqtt: Lost connection of {self.topic}, reconnecting in the background.")

    @property
    def _status_topic(self):
        """Tasmota says "Online" here. If the device disappears, the broker says "Offline" after up to 45 seconds."""
        return f"tele/{self.topic}/LWT"

    @property
    def _power_topic(self):
        return f"stat/{self.topic}/POWER"

    def _on_mqtt_message(self, client, userdata, msg):
        if msg.topic == self._power_topic:
            self.is_on = msg.payload == b"ON"
        elif msg.topic == self._status_topic:
            self.is_offline = msg.payload == b"Offline"
            print(f"Mqtt: {self.topic} is {'offline' if self.is_offline else 'online'}")
            if not self.is_offline:
                client.publish(f"cmnd/{self.topic}/POWER", "")  # Without a value it only asks for the state

    def send_command(self, command, payload):
        """Send a command to the device. Raises MqttError if it cannot be delivered to the broker."""
        # Without this check paho may queue the message and switch the device at some later reconnect
        if not self.client.is_connected():
            raise MqttError(f"{self.topic} is not connected to the MQTT broker")
        result = self.client.publish(f"cmnd/{self.topic}/{command}", payload)
        if result.rc != MQTT_ERR_SUCCESS:
            raise MqttError(f"Sending {command} {payload} to {self.topic} failed with code {result.rc}")

    def turn_on(self):
        self.send_command("POWER", "ON")

    def turn_off(self):
        self.send_command("POWER", "OFF")

    def toggle(self):
        self.send_command("POWER", "TOGGLE")
