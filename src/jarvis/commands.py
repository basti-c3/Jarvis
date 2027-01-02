"""
Everything Jarvis can switch and the words he reacts to. This is the only file to change for a new device or command.

New device:  Add a line to DEVICES. With "say" it can be switched by voice: "Jarvis, <word> on", "turn off the <word>",
             or only "<word>" to toggle it.
New command: Add a Scene to SCENES. The answer can be any text, or several variants like in replies.py.

Music comes first, then the devices, the light of the bulbs and then the scenes, each from top to bottom.
The first match is used.
"""
from dataclasses import dataclass

from jarvis import replies
from jarvis.spotify.SpotifyCommandTypes import SpotifyCommandType

STANDARD_WARMTH = 380  # Of the bulbs, from 153 (cold white) to 500 (warm white)


@dataclass(frozen=True)
class Device:
    topic: str  # Name of the device in Tasmota
    say: tuple = ()  # Words to switch it by voice
    is_light: bool = False  # Whether "turn off the lights" turns it off
    is_bulb: bool = False  # Bulbs have a color, plugs only on and off
    spoken_name: str = None  # What Jarvis calls it, if not by its name in DEVICES


@dataclass(frozen=True)
class Scene:
    say: tuple  # Any of these. ("light", "on") means the word "light" together with "on"
    answer: tuple  # Variants, or only one text. None for a greeting that fits the time of day
    on: tuple = ()  # Names of the devices
    off: tuple = ()
    brightness: int = 100  # Of the bulbs it turns on, in percent
    warmth: int = STANDARD_WARMTH
    music: str = None  # Link of a Spotify playlist, album or artist (Share > Copy link), played in random order
    music_volume: int = None  # In percent. Without it the volume stays as it is
    stops_music: bool = False
    only_if_dark: bool = False  # Switches nothing while it is light outside
    report: str = None  # "weather" (with the time, see core/morning_report.py), "news" (core/news_report.py)
    # or "calendar" (core/appointments.py)


@dataclass(frozen=True)
class LightChange:
    say: tuple  # Any of these words. Regular expressions are possible
    send: tuple  # Tasmota commands for all bulbs, see https://tasmota.github.io/docs/Commands/#light
    answer: tuple  # Variants, or only one text


DEVICES = {
    "fairy lights": Device("plug_lichterkette_1", is_light=True),
    "lamp": Device("plug_lampe_2", is_light=True),
    "tv": Device("plug_fernseher_3", spoken_name="TV socket"),  # TV and workstation, see POWER
    "kitchen": Device("plug_kueche_4", say=("kitchen",), spoken_name="kitchen socket"),
    "bulb 1": Device("bulb_1", is_light=True, is_bulb=True),
    "bulb 2": Device("bulb_2", is_light=True, is_bulb=True),
    "bulb 3": Device("bulb_3", is_light=True, is_bulb=True),
}

LIGHTS = tuple(name for name, device in DEVICES.items() if device.is_light)
BULBS = tuple(name for name, device in DEVICES.items() if device.is_bulb)
OFF_AT_NIGHT = tuple(name for name in DEVICES if name != "kitchen")

CLAP_LIGHTS = BULBS  # Clapping twice switches these on, or off if any of them is on
# After another noise switched them, or if clapping did not work. Switches them, and saves the sound for the training
MISTAKE = ("mistakes?",)

# "Lights to thirty percent" works as well. Bulbs that are off are turned on by all of these
LIGHT_EFFECTS = ("disco", "party")  # "Stop the disco" is about the lights, not about the music
STOP_EFFECT = ("Scheme", 0)  # Otherwise the disco goes on with the new light
LIGHT_CHANGES = [
    LightChange(say=("(stop|off|end).* (disco|party)", "(disco|party).* (stop|off)", "discourse"),
                send=(STOP_EFFECT, ("CT", STANDARD_WARMTH)), answer=replies.DISCO_OFF),
    LightChange(say=LIGHT_EFFECTS,  # Needs a color first, as it does not change the white light. Each bulb starts differently
                send=(("Color1", "#FF0000"), ("Speed", 1), ("Scheme", "4,{start}")), answer=replies.DISCO),
    LightChange(say=("brighter",), send=(("DimmerStep", 25), ("Dimmer", "+")), answer=replies.BRIGHTER),
    LightChange(say=("darker", "docker"),  # What the speech recognition understands
                send=(("DimmerStep", 25), ("Dimmer", "-")), answer=replies.DARKER),
    LightChange(say=("dim", "down the lights", "down the light"), send=(("Dimmer", 30),), answer=replies.DIM),
    LightChange(say=("warmer",), send=(STOP_EFFECT,) + (("CT", "+"),) * 3, answer=replies.WARMER),
    LightChange(say=("colder", "cooler"), send=(STOP_EFFECT,) + (("CT", "-"),) * 3, answer=replies.COLDER),
    LightChange(say=("warm",), send=(STOP_EFFECT, ("CT", 500)), answer=replies.WARM_LIGHT),
    LightChange(say=("cold",), send=(STOP_EFFECT, ("CT", 153)), answer=replies.COLD_LIGHT),
    LightChange(say=("neutral", "normal", "white"), send=(STOP_EFFECT, ("CT", 327)), answer=replies.NEUTRAL_LIGHT),
]

# The color code and other words for it, also what the speech recognition understands instead
COLORS = {
    "red": ("#FF0000", "read(?! (me|my|out|the (news|calendar|report)))"),
    "green": ("#00FF00", "greenlight"),
    "blue": ("#0000FF",),
    "yellow": ("#FFB000",),
    "orange": ("#FF5000",),
    "purple": ("#8000FF", "violet"),
    "pink": ("#FF2080", "paint"),
}
LIGHT_CHANGES += [LightChange(say=(name, *words), send=(("Color2", code),),
                              answer=tuple(reply.format(color=name.capitalize()) for reply in replies.COLOR))
                  for name, (code, *words) in COLORS.items()]  # Color2 keeps the brightness

# Scenes instead of "say" of the device, as that would toggle: "I need power" must never switch it off
POWER = ("power", "workstation", "work station", "tv", "television")

SCENES = [
    Scene(say=("home protocol",),
          on=BULBS, off=("fairy lights", "lamp"),
          music="https://open.spotify.com/playlist/37i9dQZF1EP6YuccBxUcC1",  # daylist, the same link for every account
          answer=replies.HOME_PROTOCOL),
    Scene(say=("news",),
          report="news",
          answer=replies.NEWS),
    Scene(say=("calendar", "calender", "appointment", "my schedule", "my agenda"),
          report="calendar",
          answer=replies.CALENDAR),
    Scene(say=("report",),  # The same as in the morning, but without the lights
          report="weather",
          answer=None),
    Scene(say=("chill", "relax"),
          on=BULBS, brightness=20, warmth=450,
          answer=replies.CHILL),
    Scene(say=("good morning", "goodmorning"),
          on=BULBS, off=("fairy lights", "lamp"), brightness=60, only_if_dark=True,
          report="weather",
          answer=replies.GOOD_MORNING),
    Scene(say=("good night", "goodnight"),
          off=OFF_AT_NIGHT, stops_music=True,
          answer=replies.GOOD_NIGHT),
    Scene(say=("goodbye", "good bye", "bye bye"),  # Jarvis himself keeps running
          off=tuple(DEVICES), stops_music=True,
          answer=replies.GOODBYE),
    Scene(say=(("light", "on"),),
          on=BULBS, off=("fairy lights", "lamp"),
          answer=replies.LIGHTS_ON),
    Scene(say=(("light", "off"),),
          off=LIGHTS,
          answer=replies.LIGHTS_OFF),
    Scene(say=("comfortable", "cozy"),
          on=("fairy lights", "lamp"), off=BULBS,
          music="https://open.spotify.com/playlist/5aFhzstqyUPMzW733NVvlG",  # Ludovico Einaudi Best Of
          music_volume=40,
          answer=replies.COZY),
    Scene(say=tuple((word, "off") for word in POWER),
          off=("tv",),
          answer=replies.POWER_OFF),
    Scene(say=POWER,
          on=("tv",),
          answer=replies.POWER_ON),
]

# Only the music, not the voice of Jarvis. "Volume to thirty percent" works as well. Regular expressions are possible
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
