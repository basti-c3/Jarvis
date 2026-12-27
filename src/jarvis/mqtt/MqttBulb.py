from jarvis.mqtt.MqttDevice import MqttDevice


class MqttBulb(MqttDevice):
    def __init__(self, client_id):
        super().__init__(client_id)

    def lights_to_normal(self):
        self.send_command("Channel4", "50")
        self.send_command("Channel5", "50")

