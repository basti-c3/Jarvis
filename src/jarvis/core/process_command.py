import re

import numpy as np

import shared.stt_config as config
from jarvis.Jarvis import jarvis
from jarvis.core.transcribe_command import transcribe_command
from jarvis.mqtt.MqttCommand import MqttCommand
from jarvis.mqtt.MqttCommandTypes import MqttCommandType
from jarvis.spotify.SpotifyCommandTypes import SpotifyCommandType

from jarvis.spotify.SpotifyCommand import SpotifyCommand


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


def process_command(command_str):
    command_str = command_str.lower().strip()
    if not command_str:
        return  # Nothing was said, most likely a false wake word detection
    command_str = correct_pause(command_str)
    switch_state = get_switch_state(command_str)

    if 'play' in command_str \
            or 'stop' in command_str\
            or 'pause' in command_str \
            or 'continue' in command_str \
            or 'resume' in command_str \
            or 'skip' in command_str\
            or 'repeat' in command_str:
        spotify_command = SpotifyCommand(command_str=command_str)

        # If a string is not found, find returns -1
        # Check order of keywords (e.g. either "stop playing" vs "play please don't stop the music")
        kw_before_play = lambda kw: 0 <= command_str.find(kw) and \
                                    (command_str.find('play') == -1
                                     or command_str.find(kw) < command_str.find('play')
                                     )
        if kw_before_play('stop') or kw_before_play('pause'):
            spotify_command.type = SpotifyCommandType.stop
        elif kw_before_play('continue') or kw_before_play('resume') or command_str == 'play':
            spotify_command.type = SpotifyCommandType.continue_playing
        elif kw_before_play('skip'):
            spotify_command.type = SpotifyCommandType.skip
        elif kw_before_play('repeat'):
            if switch_state == 'off':  # "repeat off" as well as "turn off repeat"
                spotify_command.type = SpotifyCommandType.stop_repeat
            else:
                spotify_command.type = SpotifyCommandType.repeat
        else:  # General play command. Needs to be further processed to extract the exact command
            spotify_command.extract()
        # Command is set / extracted --> execute
        spotify_command.execute()

    elif 'kitchen' in command_str:
        mqtt_command = MqttCommand(command_str=command_str)
        if switch_state == 'on':
            mqtt_command.type = MqttCommandType.kitchen_on
            mqtt_command.execute()
        elif switch_state == 'off':
            mqtt_command.type = MqttCommandType.kitchen_off
            mqtt_command.execute()
        else:
            mqtt_command.type = MqttCommandType.kitchen_toggle
            mqtt_command.execute()
    elif 'good morning' in command_str or 'goodmorning' in command_str:
        mqtt_command = MqttCommand(command_str=command_str)
        mqtt_command.type = MqttCommandType.lights_on
        mqtt_command.execute()
    elif 'good night' in command_str or 'goodnight' in command_str:
        mqtt_command = MqttCommand(command_str=command_str)
        mqtt_command.type = MqttCommandType.lights_off
        mqtt_command.execute()
    elif 'light' in command_str and switch_state is not None:
        mqtt_command = MqttCommand(command_str=command_str)
        if switch_state == 'on':
            mqtt_command.type = MqttCommandType.lights_on
        else:
            mqtt_command.type = MqttCommandType.lights_off
        mqtt_command.execute()
    elif 'comfortable' in command_str or 'cozy' in command_str:
        mqtt_command = MqttCommand(command_str=command_str)
        mqtt_command.type = MqttCommandType.cozy
        mqtt_command.execute()
    else:
        jarvis.say("Sorry Sir, I did not get that, would you mind repeating that, please?")
