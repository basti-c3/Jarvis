"""Changes the sound of recordings: shorter pauses, the sound of another recording, and always the same loudness."""
import numpy as np
import soundfile
from scipy.signal import istft, resample_poly, stft

LONGEST_PAUSE = 0.15  # Seconds
SHORTEST_PAUSE = 0.08  # Shorter silence belongs to a word, for example before a "t"
SILENCE = 10 ** (-38 / 20)  # Compared to the loud parts
STEP = 0.005  # Seconds
LOUDNESS = 10 ** (-15 / 20)
BANDS = np.geomspace(100, 10000, 24)  # Hz
SPECTRUM_RATE, WINDOW = 24000, 2048


def read_audio(path):
    audio, rate = soundfile.read(path, dtype="float32", always_2d=True)
    return audio.mean(axis=1), rate


def trim_silence(audio, rate, keep=0.1):
    loud = np.flatnonzero(np.abs(audio) > 0.02 * np.abs(audio).max())
    margin = int(keep * rate)
    return audio[max(loud[0] - margin, 0):loud[-1] + margin]


def find_pauses(audio, rate):
    """Start and end of the silent parts between words."""
    step = int(STEP * rate)
    volume = np.sqrt(np.convolve(audio ** 2, np.ones(4 * step) / (4 * step), "same"))[::step]
    loud = np.flatnonzero(volume > np.percentile(volume, 95) * SILENCE)
    return [((before + 1) * step, after * step) for before, after in zip(loud[:-1], loud[1:])
            if (after - before) * step >= SHORTEST_PAUSE * rate]


def shorten_pauses(audio, rate, longest=LONGEST_PAUSE):
    """Cuts out the middle of long pauses. The words stay the same, and so does their speed."""
    keep, fade = int(longest * rate), int(0.01 * rate)
    fade_in = np.linspace(0, 1, fade)
    while True:  # Without a long pause, a quiet sound inside of it can become a part of the silence
        pieces, position = [], 0
        for start, end in find_pauses(audio, rate):
            if end - start > keep:
                left, right = start + keep // 2, end - (keep - keep // 2)
                pieces += [audio[position:left - fade],
                           audio[left - fade:left] * (1 - fade_in) + audio[right - fade:right] * fade_in]
                position = right
        if not pieces:
            return audio
        audio = np.concatenate(pieces + [audio[position:]]).astype(np.float32)


def average_spectrum(audio, rate):
    """How loud each band is on average while speaking, in dB compared to the low bands."""
    if rate != SPECTRUM_RATE:
        divisor = np.gcd(rate, SPECTRUM_RATE)
        audio = resample_poly(audio, SPECTRUM_RATE // divisor, rate // divisor)
    frequencies, _, parts = stft(audio, SPECTRUM_RATE, nperseg=WINDOW, noverlap=WINDOW * 3 // 4)
    power = np.abs(parts) ** 2
    power = power[:, power.sum(axis=0) > 0.3 * power.sum(axis=0).mean()].mean(axis=1)
    bands = np.array([10 * np.log10(power[(frequencies >= band / 1.25) & (frequencies <= band * 1.25)].mean() + 1e-12)
                      for band in BANDS])
    return bands - bands[BANDS < 1000].mean()


def change_sound(audio, rate, bands):
    """Makes each band louder or quieter by that many dB, and gives all recordings the same loudness."""
    frequencies, _, parts = stft(audio, rate, nperseg=WINDOW, noverlap=WINDOW * 3 // 4)
    change = np.interp(np.log(np.maximum(frequencies, 50)), np.log(BANDS), bands)
    changed = istft(parts * 10 ** (change / 20)[:, None], rate, nperseg=WINDOW, noverlap=WINDOW * 3 // 4)[1][:len(audio)]
    speech = changed[np.abs(changed) > 0.02 * np.abs(changed).max()]
    changed = changed * LOUDNESS / np.sqrt((speech ** 2).mean())
    return (changed * min(1, 0.95 / np.abs(changed).max())).astype(np.float32)
