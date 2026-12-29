from jarvis.mqtt.MqttDevice import MqttDevice


class MqttBulb(MqttDevice):
    def __init__(self, client_id):
        super().__init__(client_id)

    def set_light(self, brightness, warmth):
        """Brightness in percent, warmth from 153 (cold white) to 500 (warm white)."""
        self.send_command("CT", str(warmth))
        self.send_command("Dimmer", str(brightness))

