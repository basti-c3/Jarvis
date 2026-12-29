"""
Creates training data for the small voice model: XTTS reads sentences in the voice of Jarvis, and speech recognition
checks every recording against its text. Can be stopped at any time, the next run continues.

From the src folder: python -m tts_service.text_to_speech_dev.generate_training_data --minutes 10
The result is in data/voice_training, which is not in git: "wavs" and "metadata.csv" for the training, and "log.csv".
"""
import argparse
import csv
import ctypes
import difflib
import platform
import random
import re
import time
from pathlib import Path

import numpy as np
import soundfile
import torch
import whisper
from scipy.signal import resample_poly
from whisper.normalizers import BasicTextNormalizer, EnglishTextNormalizer

from shared.paths import BASE_DIR
from tts_service.phonemes import split_languages

XTTS_MODEL = "tts_models/multilingual/multi-dataset/xtts_v2"
SPEAKER = "jarvis_avg"  # The voice, made by create_voice_profile.py
SENTENCES_FILE = Path(__file__).with_name("training_sentences.txt")
GERMAN_SENTENCES_FILE = Path(__file__).with_name("training_sentences_german.txt")
MORE_SENTENCES = BASE_DIR / "data" / "voice_training_texts"  # en.txt and de.txt, for example from old books
GERMAN_SHARE = 0.2  # Of the sentences. They teach the German sounds, which Jarvis needs for song titles
XTTS_RATE, TRAINING_RATE, WHISPER_RATE = 24000, 22050, 16000
MAX_TRIES = 3
TEMPLATE_SHARE = 0.3  # The other sentences are written ones
PAUSE = 0.03  # Seconds between two languages, in addition to the silence around each part
MIN_MATCH = 0.9  # How much of the text has to be recognized, 1 is all of it
MAX_EXTRA_LETTERS = 1  # XTTS sometimes adds a sound or a word after a short sentence
LETTERS_PER_SECOND = (7, 28)  # Outside of this, words are missing, or there are long pauses or extra sounds

SONGS = [("Titanium", "David Guetta"), ("Blinding Lights", "The Weeknd"), ("Someone Like You", "Adele"),
         ("Bohemian Rhapsody", "Queen"), ("Yellow", "Coldplay"), ("Africa", "Toto"), ("Hurt", "Johnny Cash"),
         ("Wonderwall", "Oasis"), ("Numb", "Linkin Park"), ("Thriller", "Michael Jackson"),
         ("Hips Don't Lie", "Shakira"), ("Back in Black", "AC DC"), ("Shape of You", "Ed Sheeran"),
         ("The Lazy Song", "Bruno Mars"), ("Dreams", "Fleetwood Mac")]
NUMBERS = ["two", "three", "five", "seven", "eight", "eleven", "twelve", "fourteen", "sixteen", "nineteen",
           "twenty one", "twenty six", "thirty", "forty five", "fifty eight", "seventy", "ninety nine"]
GERMAN_SONGS = [
    ("Ich lieb dich, ich lieb dich nicht", "Nina Chuba"), ("Wildberry Lillet", "Nina Chuba"),
    ("Ein Kompliment", "Sportfreunde Stiller"), ("Tage wie diese", "Die Toten Hosen"), ("Auf uns", "Andreas Bourani"),
    ("Haus am See", "Peter Fox"), ("Schüttel deinen Speck", "Peter Fox"),
    ("Männer", "Herbert Grönemeyer"), ("Der Weg", "Herbert Grönemeyer"), ("Schrei nach Liebe", "Die Ärzte"),
    ("Westerland", "Die Ärzte"), ("Durch den Monsun", "Tokio Hotel"), ("Das Beste", "Silbermond"),
    ("Leichtes Gepäck", "Silbermond"), ("Nur ein Wort", "Wir sind Helden"), ("Denkmal", "Wir sind Helden"),
    ("Einmal um die Welt", "Cro"), ("Chöre", "Mark Forster"), ("Übermorgen", "Mark Forster"), ("Applaus, Applaus", "Sportfreunde Stiller"),
    ("Zu spät", "Die Ärzte"), ("Griechischer Wein", "Udo Jürgens"), ("Atemlos durch die Nacht", "Helene Fischer"),
    ("Lieblingsmensch", "Namika"), ("Schwarz zu blau", "Peter Fox"), ("Verdammt, ich lieb dich", "Matthias Reim"),
    ("Hinterm Horizont", "Udo Lindenberg"), ("Traum", "Cro"), ("Irgendwie, irgendwo, irgendwann", "Nena"),
]
GERMAN_TEMPLATES = [  # No single words between two languages, XTTS adds nonsense to very short pieces
    "The next song is called [de]{song}[/de].", "Certainly, Sir. Here is [de]{song}[/de].",
    "Now playing your song: [de]{song}[/de].", "Here is some music by [de]{artist}[/de].",
    "I could not find the song [de]{song}[/de].", "The next song on the list is by [de]{artist}[/de].",
    "[de]{song}[/de] is the next song on the playlist.", "[de]{artist}[/de] has another song that you might like.",
    "Would you like to hear [de]{song} von {artist}[/de]?",
]
ROOMS = ["kitchen", "living room", "bedroom", "bathroom", "hallway", "office", "garage"]
DEVICES = ["lamp", "television", "heating", "coffee machine", "fan", "radio"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEATHER = ["sunny", "cloudy", "windy", "rainy", "rather cold", "unusually warm", "foggy"]
TEMPLATES = [
    "Playing {song} by {artist}.", "Certainly, Sir. Here is {song} by {artist}.", "I have added {song} to the queue.",
    "Would you like to hear something else by {artist}?", "Here is some music by {artist}, Sir.",
    "The {device} in the {room} is now on.", "I have turned off the {device} in the {room}.",
    "It is {number} degrees in the {room}.", "Your timer for {number} minutes has started.",
    "{day} will be {weather}, with up to {number} degrees.", "Shall I switch off the {device}, Sir?",
    "It is {number} minutes past {hour}.", "I will wake you on {day} at half past {hour}.",
    "The fairy lights in the {room} are now on.", "The fairy lights have been on for {number} hours.",
    "The {device} has been running for {number} hours. Is that intentional?",
]


def read_sentences(*paths):
    """From the last to the first, as they are taken from the end."""
    lines = [line.strip() for path in paths if path.exists() for line in path.read_text(encoding="utf-8").splitlines()]
    return [line for line in reversed(lines) if line]


def create_sentences(rng):
    """First the written sentences mixed with templates, then only templates until all combinations are used."""
    english = read_sentences(SENTENCES_FILE, MORE_SENTENCES / "en.txt")
    german = [f"[de]{sentence}[/de]" 
              for sentence in read_sentences(GERMAN_SENTENCES_FILE, MORE_SENTENCES / "de.txt")]

    def fill_template(is_german):
        song, artist = rng.choice(GERMAN_SONGS if is_german else SONGS)
        return rng.choice(GERMAN_TEMPLATES if is_german else TEMPLATES).format(
            song=song, artist=artist, number=rng.choice(NUMBERS), room=rng.choice(ROOMS), day=rng.choice(DAYS),
            device=rng.choice(DEVICES), weather=rng.choice(WEATHER), hour=rng.choice(NUMBERS[:7]))

    seen, failures = set(), 0
    while failures < 1000:
        is_german = rng.random() < GERMAN_SHARE
        written = german if is_german else english
        use_template = not written or rng.random() < TEMPLATE_SHARE
        sentence = fill_template(is_german) if use_template else written.pop()
        if sentence in seen:
            failures += 1
            continue
        failures = 0
        seen.add(sentence)
        yield sentence


def keep_awake():
    """Standby makes everything run at less than half the speed. Windows goes back to normal when this program ends."""
    if platform.system() == "Windows":
        continuous, system_required, display_required = 0x80000000, 0x1, 0x2
        if not ctypes.windll.kernel32.SetThreadExecutionState(continuous | system_required | display_required):
            print("Could not keep the computer awake, please turn off standby yourself.")


def load_xtts():
    from TTS.api import TTS
    from TTS.config.shared_configs import BaseDatasetConfig
    from TTS.tts.configs.xtts_config import XttsConfig
    from TTS.tts.models.xtts import XttsArgs, XttsAudioConfig
    torch.serialization.add_safe_globals([XttsConfig, XttsAudioConfig, BaseDatasetConfig, XttsArgs])
    return TTS(model_name=XTTS_MODEL).to("cuda")


def trim_silence(audio, rate, keep=0.1):
    loud = np.flatnonzero(np.abs(audio) > 0.02 * np.abs(audio).max())
    margin = int(keep * rate)
    return audio[max(loud[0] - margin, 0):loud[-1] + margin]


class Checker:
    def __init__(self):
        self.model = whisper.load_model("base", device="cpu")  # The graphics card is busy with XTTS
        self.normalize = {"en": EnglishTextNormalizer(), "de": BasicTextNormalizer()}

    def check(self, text, audio, language="en"):
        """Returns how well the recording matches (0 to 1), what was understood, and the reason to reject it or None."""
        letters_per_second = len(text) / (len(audio) / XTTS_RATE)
        heard = self.model.transcribe(resample_poly(audio, WHISPER_RATE, XTTS_RATE).astype(np.float32), language=language,
                                      fp16=False, condition_on_previous_text=False)["text"].strip()
        # Without spaces, as "fire brigade" and "firebrigade" sound the same
        expected, got = (self.normalize[language](t).replace(" ", "") for t in (text, heard))
        matcher = difflib.SequenceMatcher(None, expected, got, autojunk=False)
        match = matcher.ratio()
        if match < MIN_MATCH:
            return match, heard, "text"
        _, expected_start, expected_end, got_start, got_end = matcher.get_opcodes()[-1]
        if (got_end - got_start) - (expected_end - expected_start) > MAX_EXTRA_LETTERS:
            return match, heard, "ending"
        if not LETTERS_PER_SECOND[0] <= letters_per_second <= LETTERS_PER_SECOND[1]:
            return match, heard, "speed"
        return match, heard, None


def speak(tts, checker, text, speaker=SPEAKER):
    """Speaks each language on its own, as XTTS cannot mix them. Returns the audio and the worst result of the checks."""
    pieces, results = [], []
    for language, part in split_languages(text):
        if not re.search(r"\w", part):
            continue  # Only the full stop after a German title
        spoken_text = part if language == "en" else part.rstrip(".")  # In German, XTTS may read "Punkt" out loud
        audio = np.array(tts.tts(text=spoken_text, speaker=speaker, language=language, split_sentences=False), dtype=np.float32)
        audio = trim_silence(audio, XTTS_RATE)
        results.append(checker.check(part, audio, language))
        pieces += [audio, np.zeros(int(PAUSE * XTTS_RATE), dtype=np.float32)]
    rejected = next((reason for _, _, reason in results if reason), None)
    return np.concatenate(pieces[:-1]), min(match for match, _, _ in results), " / ".join(r[1] for r in results), rejected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=float, default=10, help="How much speech to have in the end")
    parser.add_argument("--out", type=Path, default=BASE_DIR / "data" / "voice_training")
    parser.add_argument("--speaker", default=SPEAKER, help="Name of the voice. For another one, use another --out folder")
    args = parser.parse_args()
    wavs = args.out / "wavs"
    wavs.mkdir(parents=True, exist_ok=True)
    log_path, metadata_path = args.out / "log.csv", args.out / "metadata.csv"

    done, seconds, count = set(), 0.0, 0
    if log_path.exists():
        with log_path.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                count += 1
                if not row["rejected"]:
                    seconds += float(row["seconds"])
                if not row["rejected"] or int(row["try"]) == MAX_TRIES:
                    done.add(row["text"])
        print(f"Continuing with {seconds / 60:.1f} minutes")

    keep_awake()
    torch.manual_seed(count)  # Not the same result again when continuing
    tts, checker = load_xtts(), Checker()
    start = time.time()
    with log_path.open("a", encoding="utf-8", newline="") as log_file, metadata_path.open("a", encoding="utf-8") as metadata:
        log = csv.writer(log_file)
        if log_file.tell() == 0:
            log.writerow(["name", "try", "seconds", "match", "rejected", "text", "heard"])
        for text in create_sentences(random.Random(1)):
            if seconds >= args.minutes * 60:
                break
            if text in done:
                continue
            for attempt in range(1, MAX_TRIES + 1):
                count += 1
                name = f"jarvis_{count:05d}"
                began = time.time()
                audio, match, heard, rejected = speak(tts, checker, text, args.speaker)
                duration = len(audio) / XTTS_RATE
                if not rejected:
                    soundfile.write(wavs / f"{name}.wav", resample_poly(audio, TRAINING_RATE // 150, XTTS_RATE // 150),
                                    TRAINING_RATE, subtype="PCM_16")
                    metadata.write(f"{name}||{text}\n")
                    metadata.flush()
                    seconds += duration
                log.writerow([name, attempt, f"{duration:.2f}", f"{match:.2f}", rejected or "", text, heard])
                log_file.flush()
                print(f"PROGRESS {seconds / 60:.1f} min after {(time.time() - start) / 60:.1f} min "
                      f"(took {time.time() - began:.1f} s): "
                      f"{'REJECTED ' + rejected if rejected else 'ok'} | {text} | {heard}", flush=True)
                if not rejected:
                    break
    print(f"DONE: {seconds / 60:.1f} minutes of speech in {args.out}")


if __name__ == "__main__":
    main()
