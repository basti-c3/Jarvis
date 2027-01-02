import re
import threading

import shared.stt_config as config
from jarvis import replies
from jarvis.commands import FULL_VOLUME, LIGHT_EFFECTS, LOUDER, MISTAKE, MUSIC, QUIETER, SCENES, VOLUME_STEP
from jarvis.Jarvis import jarvis
from jarvis.core.clap_samples import clap_samples
from jarvis.core.music_volume import music_volume
from jarvis.mqtt.MqttService import NUMBERS, get_percent, mqtt_service
from jarvis.spotify.SpotifyCommand import SpotifyCommand
from jarvis.spotify.SpotifyCommandTypes import SpotifyCommandType
from jarvis.spotify.SpotifyService import spotify_service

# After these words the command certainly goes on: "play something by", "lights to thirty"
UNFINISHED_ENDINGS = {"play", "a", "an", "the", "some", "by", "from", "to", "at", "of", "and", "my", *NUMBERS}
MUSIC_WORDS = ("play", *(word for words, _ in MUSIC for word in words),
               *(word for scene in SCENES if scene.music or scene.stops_music for word in scene.say if isinstance(word, str)))


def correct_pause(command_str):
    """The speech recognition often understands "pass", "past" or "poses a music" instead of "pause (the music)"."""
    return re.sub(r"^(paws|pass|past|pose|poses|poser)(?=( (the|a|this))?( (music|song))?$)", "pause", command_str)


def get_switch_state(command_str):
    """
    Returns "on" or "off", whichever is said first, or None. Only whole words count: "one" does not mean "on".
    """
    match = re.search(r"\b(on|off)\b", command_str)
    return match.group(1) if match else None


def get_music_command(command_str, switch_state):
    """The Spotify command, or None if the command is not about music. See jarvis/commands.py for the words."""
    if 'play' not in command_str and any(word in command_str for word in LIGHT_EFFECTS):
        return None  # "stop the disco"
    # Check the order: "stop playing" is a command, but "play don't stop me now" is a song
    before_play = command_str.split('play', 1)[0]
    spotify_command = SpotifyCommand(command_str=command_str)
    for words, command_type in MUSIC:
        if any(word in before_play for word in words):
            if command_type == SpotifyCommandType.repeat and switch_state == 'off':
                command_type = SpotifyCommandType.stop_repeat  # "repeat off" as well as "turn off repeat"
            spotify_command.type = command_type
            return spotify_command
    if command_str == 'play':
        spotify_command.type = SpotifyCommandType.continue_playing
    elif 'play' in command_str:
        spotify_command.extract()  # Find out what to play
    else:
        return None
    return spotify_command


def is_mistake(command_str):
    """Whether it is about claps that were missed, or another noise that was taken for claps."""
    return 'play' not in command_str and any(re.search(rf"\b({pattern})\b", command_str) for pattern in MISTAKE)


def get_volume_change(command_str):
    """A function that turns the current music volume into the new one, or None if the command is not about the volume."""
    def is_said(patterns):
        return any(re.search(rf"\b({pattern})\b", command_str) for pattern in patterns)

    if 'play' in command_str and not re.fullmatch(r"play (it |the music )?(louder|quieter|softer)", command_str):
        return None  # "play louder than words" is a song
    if is_said(("lights?", "likes", "bulbs?", "speak", "talk", "your (volume|voice)", "voice")):
        return None  # Not about the music
    if any(word in command_str for words, _ in MUSIC for word in words):
        return None  # "stop the music, it is too loud"
    percent = get_percent(command_str)
    if percent is not None and is_said(("volume", "music")) and not is_said(("louder", "quieter", "softer")):
        return lambda volume: percent
    if is_said(FULL_VOLUME):
        return lambda volume: 100
    if is_said(LOUDER):
        return lambda volume: max(volume * VOLUME_STEP, volume + 2)  # Also louder if it is almost silent
    if is_said(QUIETER):
        return lambda volume: max(volume / VOLUME_STEP, min(volume, 1))  # Never silent
    return None


def change_music_volume(volume_change):
    percent = music_volume.change(volume_change)
    if percent is None:
        jarvis.say(replies.VOLUME_FAILED)
    else:
        jarvis.say(replies.VOLUME, percent=percent)


def get_end_pause(command_str):
    """How many seconds of silence end the command, or None if it does not seem to be complete yet."""
    command_str = correct_pause(command_str.strip())
    words = command_str.split()
    if words and words[-1] not in UNFINISHED_ENDINGS:
        switch_state = get_switch_state(command_str)
        music_command = get_music_command(command_str, switch_state)
        if is_mistake(command_str) or get_volume_change(command_str) or (music_command and isinstance(music_command.type, SpotifyCommandType)):
            return config.KNOWN_COMMAND_END_PAUSE_LENGTH
        if music_command:
            return config.PLAY_COMMAND_END_PAUSE_LENGTH
        if mqtt_service.find_action(command_str, switch_state):
            return config.KNOWN_COMMAND_END_PAUSE_LENGTH
    return None


def prepare_command(command_str):
    """Called while the command is still spoken. Looks for the Spotify player as soon as it is about music."""
    if any(word in command_str for word in MUSIC_WORDS) and not spotify_service.is_prepared():
        threading.Thread(target=spotify_service.prepare, daemon=True).start()


def process_command(command_str, is_repetition=False):
    """
    :param is_repetition: Whether Jarvis has already asked to repeat the command. He only asks once
    :return: Whether he asked to repeat it now, so that he has to listen again
    """
    command_str = command_str.lower().strip()
    if not command_str:
        return False  # Nothing was said, most likely a false wake word detection
    command_str = correct_pause(command_str)
    switch_state = get_switch_state(command_str)

    if is_mistake(command_str):
        clap_samples.report_mistake()
        return False

    volume_change = get_volume_change(command_str)
    if volume_change:
        change_music_volume(volume_change)
        return False

    music_command = get_music_command(command_str, switch_state)
    if music_command:
        music_command.execute()
    elif not mqtt_service.execute(command_str, switch_state):
        jarvis.say(replies.NOT_UNDERSTOOD)
        if not is_repetition:
            jarvis.say(replies.ASK_AGAIN)
            return True
    return False
