"""
If two claps turn on the lights while your phone is not in the wifi, Jarvis asks whether you are there. Without a "yes"
he turns them off again, as it was probably another noise. For this, PHONE_NAME in the .env file has to be the name of the phone in the router.
"""
import json
import os
import re
import socket
import subprocess
import threading
import time

import shared.stt_config as config
from jarvis import replies
from jarvis.core.clap_samples import clap_samples
from jarvis.Jarvis import jarvis
from jarvis.mqtt.MqttService import mqtt_service
from shared.utils import Warn

SECONDS_TO_FIND = 20  # A phone that sleeps can take more than 8 seconds to answer
SECONDS_TO_ANSWER = 5  # For you, after the question
TRUST_YES = 30 * 60  # Seconds without another question, e.g. if the battery of the phone is empty
YES = re.compile(r"\b(yes|yeah|i am here)\b")
ANSWERS = ("yes", "yeah", "yes sir", "yes i am", "yes i am here", "i am here", "no")  # Everything else is no "yes"


def is_phone_home(name):
    """Asks with ARP, as a sleeping phone does not answer a ping. Raises OSError if it cannot be found out."""
    try:
        address = socket.gethostbyname(name)
    except socket.gaierror:
        return False  # The router has already forgotten it
    route = subprocess.run(["ip", "-j", "route", "get", address], capture_output=True, text=True, timeout=5)
    try:
        interface = json.loads(route.stdout)[0]["dev"]
    except (ValueError, LookupError):
        raise OSError(f"No connection to the network: {route.stderr.strip()}")
    # Only the administrator may do this
    search = subprocess.run(["sudo", "-n", "arping", "-f", "-w", str(SECONDS_TO_FIND), "-I", interface, address],
                            capture_output=True, text=True, timeout=SECONDS_TO_FIND + 5)
    if "ARPING" not in search.stdout:
        raise OSError(f"arping does not work: {search.stderr.strip()}")
    return search.returncode == 0


class Presence:
    def __init__(self):
        self._has_to_ask = False
        self._is_searching = False
        self._last_yes = None

    def check(self):
        """Looks for the phone in the background, as this can take a while."""
        name = os.getenv("PHONE_NAME")
        if not name or self._is_searching or (self._last_yes and time.monotonic() - self._last_yes < TRUST_YES):
            return
        self._is_searching = True
        threading.Thread(target=self._search, args=(name,), daemon=True).start()

    def _search(self, name):
        try:
            is_home = is_phone_home(name)
            print(f"The phone is {'at home' if is_home else 'not in the wifi'}.")
            self._has_to_ask = not is_home
        except (OSError, subprocess.SubprocessError) as error:  # Better light than a question every time
            Warn(f"Could not look for the phone: {error}")
        finally:
            self._is_searching = False

    def has_to_ask(self):
        """:return: Whether to ask now. Only true once"""
        if not self._has_to_ask:
            return False
        self._has_to_ask = False
        return mqtt_service.is_any_light_on()  # Could have been turned off in the meantime

    def ask(self):
        jarvis.say(replies.ARE_YOU_THERE)

    @staticmethod
    def get_end_pause(answer):
        """Seconds of silence after which the answer is complete, None if it is not yet."""
        return config.KNOWN_COMMAND_END_PAUSE_LENGTH if YES.search(answer) else None

    def answer(self, answer):
        """:param answer: What was understood, or None"""
        if answer and YES.search(answer):
            self._last_yes = time.monotonic()
            jarvis.say(replies.YOU_ARE_THERE)
        else:
            clap_samples.nobody_there()
            mqtt_service.turn_off_lights(replies.NOBODY_THERE)


presence = Presence()
