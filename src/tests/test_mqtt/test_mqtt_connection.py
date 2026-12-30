import socket
import threading
import time

import pytest

from jarvis import replies
from jarvis.mqtt import MqttDevice as device_module
from jarvis.mqtt.MqttBulb import MqttBulb
from jarvis.mqtt.MqttError import MqttError
from jarvis.mqtt.MqttService import mqtt_service
from jarvis.spotify.SpotifyService import spotify_service


def wait_until(condition, timeout=10):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


class FakeBroker:
    """Accepts one MQTT client after another and stores the raw bytes they send."""

    def __init__(self, port=0):
        self.received = b""
        self.connection = None
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", port))
        self.port = self.listener.getsockname()[1]

    def start(self):
        self.listener.listen()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                self.connection, _ = self.listener.accept()
                self.connection.recv(1024)  # CONNECT
                self.connection.sendall(b"\x20\x02\x00\x00")  # CONNACK, accepted
                while data := self.connection.recv(1024):
                    self.received += data
            except OSError:
                if self.listener.fileno() == -1:
                    return


@pytest.fixture
def broker(monkeypatch):
    fake_broker = FakeBroker()
    monkeypatch.setattr(device_module, "MQTT_BROKER", "127.0.0.1")
    monkeypatch.setattr(device_module, "MQTT_PORT", fake_broker.port)
    yield fake_broker
    fake_broker.listener.close()


@pytest.fixture
def bulb(broker):
    device = MqttBulb("test_bulb")
    yield device
    device.client.disconnect()
    device.client.loop_stop()


def test_no_success_message_without_broker(spoken, monkeypatch):
    monkeypatch.setattr(spotify_service, "pause_silently", lambda: None)
    assert mqtt_service.execute("good night", None)
    assert spoken.is_one_of(replies.DEVICE_FAILED)


def test_connects_when_broker_starts_later(broker, bulb):
    with pytest.raises(MqttError):
        bulb.turn_on()
    broker.start()
    assert wait_until(bulb.client.is_connected)
    bulb.turn_off()
    assert wait_until(lambda: b"cmnd/test_bulb/POWEROFF" in broker.received)
    assert b"POWERON" not in broker.received  # The failed command must not be sent later


def test_reconnects_after_connection_loss(broker, bulb):
    broker.start()
    assert wait_until(bulb.client.is_connected)
    broker.connection.shutdown(socket.SHUT_RDWR)
    assert wait_until(lambda: not bulb.client.is_connected())
    assert wait_until(bulb.client.is_connected)
    bulb.set_light(100, 327)
    assert wait_until(lambda: b"cmnd/test_bulb/Dimmer100" in broker.received)


def status_message(status, topic=b"tele/test_bulb/LWT"):
    return bytes([0x31, 2 + len(topic) + len(status), 0, len(topic)]) + topic + status


def test_notices_when_the_device_goes_offline_and_comes_back(broker, bulb):
    broker.start()
    assert wait_until(lambda: b"tele/test_bulb/LWT" in broker.received)  # Asks for the status
    assert not bulb.is_offline
    broker.connection.sendall(status_message(b"Offline"))
    assert wait_until(lambda: bulb.is_offline)
    broker.connection.sendall(status_message(b"Online"))
    assert wait_until(lambda: not bulb.is_offline)


def test_knows_whether_the_device_is_on(broker, bulb):
    broker.start()
    assert wait_until(lambda: b"tele/test_bulb/LWT" in broker.received)
    assert bulb.is_on is None
    broker.connection.sendall(status_message(b"Online"))
    assert wait_until(lambda: b"cmnd/test_bulb/POWER" in broker.received)  # Asks for it
    for state in (b"ON", b"OFF"):
        broker.connection.sendall(status_message(state, topic=b"stat/test_bulb/POWER"))
        assert wait_until(lambda: bulb.is_on is (state == b"ON"))
