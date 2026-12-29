# Settings for the vosk input
from vosk import SetLogLevel

KEYWORD = "jarvis".lower()  # make sure it is lower case!

BUFFER_DURATION = 0.032  # Duration of each buffer in seconds
AUDIO_RATE = 16000  # Sampling rate should be 16000 Hz for vosk
CHANNELS = 1  # Mono vosk for vosk
MAX_COMMAND_LENGTH = 12  # maximum seconds of commands
COMMAND_END_PAUSE_LENGTH = 1.5  # length of pause to stop a command
PLAY_COMMAND_END_PAUSE_LENGTH = 1.2  # "play ..." can always go on, but mostly does not
KNOWN_COMMAND_END_PAUSE_LENGTH = 0.6  # Commands like "louder". The last word is understood up to 0.5 seconds late
RESET_AUDIO_BUFFER_AFTER = 2
SILENCE_THRESHOLD = 0.01 * 32767  # mean energy level threshold to detect a pause (the 32767 because of int16 format)
PRE_ROLL_SECONDS = 2.5  # tuneable
PRE_ROLL_SAMPLES = int(PRE_ROLL_SECONDS * AUDIO_RATE)
INITIAL_PAUSE_TIME = 2  # Additional time to think after the wake word or the reply to it
REPLY_PAUSE_LENGTH = 0.5  # Jarvis replies if there is only silence for this long after the wake word
DEV = True
SetLogLevel(-1)  # To remove all the annoying logs

# Audio device plugged into which ports
AUDIO_DEVICE_NAME = 'plughw:2,0'