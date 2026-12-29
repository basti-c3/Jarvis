"""
Everything Jarvis can switch and the words he reacts to. This is the only file to change for a new device or command.

New device:  Add a line to DEVICES. With "say" it can be switched by voice: "Jarvis, <word> on", "turn off the <word>",
             or only "<word>" to toggle it.
New command: Add a Scene to SCENES. The answer can be any text.

Music comes first, then the devices, the light of the bulbs and then the scenes, each from top to bottom.
The first match is used.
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
    brightness: int = 100  # Of the bulbs it turns on, in percent
    warmth: int = 327  # From 153 (cold white) to 500 (warm white)
    music: str = None  # Link of a Spotify playlist, album or artist (Share > Copy link), played in random order
    music_volume: int = None  # In percent. Without it the volume stays as it is


@dataclass(frozen=True)
class LightChange:
    say: tuple  # Any of these words. Regular expressions are possible
    send: tuple  # Tasmota commands for all bulbs, see https://tasmota.github.io/docs/Commands/#light
    answer: str


# One of these is said if nothing follows after "Jarvis". Short and without words that are commands
REPLIES = (
    "Yes, Sir?",
    "At your service.",
    "I was just napping, Sir.",
    "I'm listening, Sir.",
    "What can I do for you?",
    "Up and running, Sir.",
    "Ready when you are.",
    "Go ahead, Sir.",
    "At your command, Sir.",
    "What do you need, Sir?",
)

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

# "Lights to thirty percent" works as well. Bulbs that are off are turned on by all of these
BRIGHTNESS_ANSWER = "The lights are now at {percent} percent."
LIGHT_EFFECTS = ("disco", "party")  # "Stop the disco" is about the lights, not about the music
STOP_EFFECT = ("Scheme", 0)  # Otherwise the disco goes on with the new light
LIGHT_CHANGES = [
    LightChange(say=("(stop|off|end).* (disco|party)", "(disco|party).* (stop|off)", "discourse"),
                send=(STOP_EFFECT, ("CT", 327)), answer="The party is over, Sir."),
    LightChange(say=LIGHT_EFFECTS,  # Needs a color first, as it does not change the white light. Each bulb starts differently
                send=(("Color1", "#FF0000"), ("Speed", 1), ("Scheme", "4,{start}")), answer="Let's party, Sir!"),
    LightChange(say=("brighter",), send=(("DimmerStep", 25), ("Dimmer", "+")), answer="A little brighter, Sir."),
    LightChange(say=("darker", "docker"),  # What the speech recognition understands
                send=(("DimmerStep", 25), ("Dimmer", "-")), answer="A little darker, Sir."),
    LightChange(say=("dim", "down the lights", "down the light"), send=(("Dimmer", 30),), answer="Dimming the lights, Sir."),
    LightChange(say=("warmer",), send=(STOP_EFFECT,) + (("CT", "+"),) * 3, answer="A little warmer, Sir."),
    LightChange(say=("colder", "cooler"), send=(STOP_EFFECT,) + (("CT", "-"),) * 3, answer="A little colder, Sir."),
    LightChange(say=("warm",), send=(STOP_EFFECT, ("CT", 500)), answer="Warm light, Sir."),
    LightChange(say=("cold",), send=(STOP_EFFECT, ("CT", 153)), answer="Cold light, Sir."),
    LightChange(say=("neutral", "normal", "white"), send=(STOP_EFFECT, ("CT", 327)), answer="Neutral light, Sir."),
]

# The color code and other words for it, also what the speech recognition understands instead
COLORS = {
    "red": ("#FF0000", "read"),
    "green": ("#00FF00", "greenlight"),
    "blue": ("#0000FF",),
    "yellow": ("#FFB000",),
    "orange": ("#FF5000",),
    "purple": ("#8000FF", "violet"),
    "pink": ("#FF2080", "paint"),
}
LIGHT_CHANGES += [LightChange(say=(name, *words), send=(("Color2", code),), answer=f"{name.capitalize()} light, Sir.")
                  for name, (code, *words) in COLORS.items()]  # Color2 keeps the brightness

SCENES = [
    Scene(say=("chill", "relax"),
          on=BULBS, brightness=20, warmth=450,
          answer="Time to relax, Sir."),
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
          music="https://open.spotify.com/playlist/5aFhzstqyUPMzW733NVvlG",  # Ludovico Einaudi Best Of
          music_volume=40,
          answer="Enjoy a comfortable evening!"),
]

# Only the music, not the voice of Jarvis. "Volume to thirty percent" works as well. Regular expressions are possible
VOLUME_ANSWER = "The music is now at {percent} percent."
VOLUME_STEP = 1.5  # "Louder" multiplies the volume by this, "quieter" divides it
LOUDER = ("louder", "turn(ed)? up", "(turn|turned) (it|the music|the volume) up", "(volume|music) up",
          "(increase|raise) the (volume|music)", "too? quiet")
QUIETER = ("quieter", "softer", "turn(ed)? down", "(turn|turned) (it|the music|the volume) down", "(volume|music) down",
           "(decrease|reduce|lower|load) the (volume|music)", "too? loud")  # "Lower" is understood as "load"
FULL_VOLUME = ("(full|maximum) volume",)

# Everything else with the word "play" searches for music, see SpotifyCommand
MUSIC = [
    (("stop", "pause"), SpotifyCommandType.stop),
    (("continue", "resume"), SpotifyCommandType.continue_playing),
    (("skip",), SpotifyCommandType.skip),
    (("repeat",), SpotifyCommandType.repeat),  # With "off" it stops repeating
]
