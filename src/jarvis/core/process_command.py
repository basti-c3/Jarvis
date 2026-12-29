import re

import numpy as np

import shared.stt_config as config
from jarvis.commands import LIGHT_EFFECTS, MUSIC
from jarvis.Jarvis import jarvis
from jarvis.core.transcribe_command import transcribe_command
from jarvis.mqtt.MqttService import mqtt_service
from jarvis.spotify.SpotifyCommand import SpotifyCommand
from jarvis.spotify.SpotifyCommandTypes import SpotifyCommandType


def record_command(audio_buffer: np.array, new_audio_chunk: np.array, detected_silence_time: int, test_command=None):
    audio_buffer = np.concatenate((audio_buffer, new_audio_chunk))

    is_end_of_command = detected_silence_time >= config.COMMAND_END_PAUSE_LENGTH

    command_length_exceeded = len(audio_buffer) > config.AUDIO_RATE * config.MAX_COMMAND_LENGTH
    if is_end_of_command or command_length_exceeded:
        if is_end_of_command:
            print("Detected pause in speech. Ending command capture...")
        else:
            print(f"Maximum command length of {config.MAX_COMMAND_LENGTH} was reached. Ending command capture...")
        if test_command is None:
            command_str = transcribe_command(audio_buffer)
            print(f"Command: {command_str}")
        else:
            command_str = test_command

        if command_str is not None:
            process_command(command_str)  # Process command
        return True, audio_buffer
    return False, audio_buffer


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


def process_command(command_str):
    command_str = command_str.lower().strip()
    if not command_str:
        return  # Nothing was said, most likely a false wake word detection
    command_str = correct_pause(command_str)
    switch_state = get_switch_state(command_str)

    music_command = get_music_command(command_str, switch_state)
    if music_command:
        music_command.execute()
    elif not mqtt_service.execute(command_str, switch_state):
        jarvis.say("Sorry Sir, I did not get that, would you mind repeating that, please?")
