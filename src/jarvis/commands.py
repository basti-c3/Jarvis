"""
Everything Jarvis can switch and the words he reacts to. This is the only file to change for a new device or command.

New device:  Add a line to DEVICES. With "say" it can be switched by voice: "Jarvis, <word> on", "turn off the <word>",
             or only "<word>" to toggle it.
New command: Add a Scene to SCENES. The answer can be any text.

Music comes first, then the devices and then the scenes, each from top to bottom. The first match is used.
"""
from dataclasses import dataclass

from jarvis.spotify.SpotifyCommandTypes import SpotifyCommandType


@dataclass(frozen=True)
class Device:
    topic: str  # Name of the device in Tasmota
    say: tuple = ()  # Words to switch it by voice
    is_light: bool = False  # Whether "good night" turns it off
    is_bulb: bool = False  # Bulbs have a color, plugs only on and off


@dataclass(frozen=True)
class Scene:
    say: tuple  # Any of these. ("light", "on") means the word "light" together with "on"
    answer: str
    on: tuple = ()  # Names of the devices
    off: tuple = ()


DEVICES = {
    "fairy lights": Device("plug_lichterkette_1", is_light=True),
    "lamp": Device("plug_lampe_2", is_light=True),
    "tv": Device("plug_fernseher_3"),
    "kitchen": Device("plug_kueche_4", say=("kitchen",)),
    "bulb 1": Device("bulb_1", is_light=True, is_bulb=True),
    "bulb 2": Device("bulb_2", is_light=True, is_bulb=True),
    "bulb 3": Device("bulb_3", is_light=True, is_bulb=True),
}
DEVICE_ANSWER = "Of course, here you go!"

LIGHTS = tuple(name for name, device in DEVICES.items() if device.is_light)
BULBS = tuple(name for name, device in DEVICES.items() if device.is_bulb)

SCENES = [
    Scene(say=("good morning", "goodmorning"),
          on=BULBS, off=("fairy lights", "lamp"),
          answer="Turning on the lights. Good morning, Sir!"),
    Scene(say=("good night", "goodnight"),
          off=LIGHTS,
          answer="Turning off the lights. Good night, Sir!"),
    Scene(say=(("light", "on"),),
          on=BULBS, off=("fairy lights", "lamp"),
          answer="Turning on the lights. Good morning, Sir!"),
    Scene(say=(("light", "off"),),
          off=LIGHTS,
          answer="Turning off the lights. Good night, Sir!"),
    Scene(say=("comfortable", "cozy"),
          on=("fairy lights", "lamp"), off=BULBS,
          answer="Enjoy a comfortable evening!"),
]

# Everything else with the word "play" searches for music, see SpotifyCommand
MUSIC = [
    (("stop", "pause"), SpotifyCommandType.stop),
    (("continue", "resume"), SpotifyCommandType.continue_playing),
    (("skip",), SpotifyCommandType.skip),
    (("repeat",), SpotifyCommandType.repeat),  # With "off" it stops repeating
]
