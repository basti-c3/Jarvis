import os
import platform

import numpy as np
import soundfile as sf
import sounddevice as sd
from dotenv import dotenv_values
from scipy.signal import resample_poly

from shared.paths import ENV_FILE_PATH


def Warn(message, *args):
    # This prints a warning in red color into the terminal without breaking the code at the point of the warning
    if args:  # Checks if args is not empty
        message = f"{message} {args}"
    if os.getenv("NO_COLOR"):  # Set for the services, as the color codes make their logs unreadable
        print(message)
    else:
        print(f"\033[91m{message}\033[0m")


SLOW_SIGNAL: str = "[slower {}]"  # In front of a text that Jarvis should say more slowly, 1.2 is a little
STOP_SIGNAL: str = "protocol suicide"


def _raise_device_not_found(kind, devices):
    names = ", ".join(f"'{dev['name']}'" for dev in devices) or "none"
    raise RuntimeError(f"No Anker {kind} found! Is it plugged in? Available audio devices: {names}")


def rescan_audio_devices():
    """The list of devices is only read at the start of the program, this reads it again."""
    sd._terminate()
    sd._initialize()


def find_anker_usb_mic(name_substring="Anker"):
    devices = sd.query_devices()
    for i, dev in enumerate(devices):
        if dev['max_input_channels'] > 0 and name_substring.lower() in dev['name'].lower():
            return i, dev['default_samplerate']
    if platform.system() != "Windows":
        _raise_device_not_found("mic", devices)
    Warn("No Anker mic found! Is it plugged in?")
    return 1, 48000


def find_anker_usb_speaker(name_substring="Anker"):
    devices = sd.query_devices()
    for i, dev in enumerate(devices):
        if dev['max_output_channels'] > 0 and name_substring.lower() in dev['name'].lower():
            return i, dev['default_samplerate']
    if platform.system() != "Windows":
        _raise_device_not_found("speaker", devices)
    Warn("No Anker speaker found! Is it plugged in?")
    return 3, 48000


def resample_audio(samples: np.ndarray, input_rate, output_rate, output_int16=True) -> np.ndarray:
    """
    samples: int16 mono input at input_rate
    returns: int16 mono output at output_rate
    """
    if input_rate == output_rate:
        return samples
    # Convert to float for resampling
    samples_f = samples.astype(np.float32)

    # Resample
    resampled = resample_poly(samples_f, output_rate, input_rate)

    if not output_int16:
        return resampled

    # Back to int16
    return np.clip(resampled, -32768, 32767).astype(np.int16)


def get_volume_factor():
    """JARVIS_VOLUME of the .env file in percent. Read for every sound, so a change works without a restart."""
    setting = dotenv_values(ENV_FILE_PATH).get("JARVIS_VOLUME") or "100"
    try:
        return max(0.0, float(setting.strip().rstrip("%")) / 100)
    except ValueError:
        Warn(f"JARVIS_VOLUME has to be a number like 50, but is '{setting}'. Using 100.")
        return 1.0


def play_audio_file(file_path, out_device, play_samplerate, volume=0.3):
    sd.stop()
    data, samplerate = sf.read(file_path, dtype='float32')
    if samplerate != play_samplerate:
        data = resample_audio(data, samplerate, play_samplerate, output_int16=False)

    # Scale volume (keep float32)
    data = np.clip(data * volume * get_volume_factor(), -1.0, 1.0)

    sd.play(data, play_samplerate, device=out_device)
    sd.wait()  # Wait until playback is done
