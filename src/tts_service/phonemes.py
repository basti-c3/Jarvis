"""
Turns text into the sounds the small voice model reads. German parts are marked: "Playing [de]Ein Kompliment[/de]."
Needs the program espeak-ng. Also used for the training, so that the voice always gets the sounds it has learned.
"""
import re
import subprocess
from functools import lru_cache

ESPEAK_LANGUAGES = {"en": "en-gb", "de": "de"}
PUNCTUATION = re.compile(r"\s*([,.!?;:]+)\s*")


def split_languages(text):
    """'Playing [de]Yellow[/de] now' -> [('en', 'Playing'), ('de', 'Yellow'), ('en', 'now')]"""
    parts = []
    for number, part in enumerate(re.split(r"\[de\](.*?)\[/de\]", text)):
        if part.strip():
            parts.append(("de" if number % 2 else "en", part.strip()))
    return parts


@lru_cache(maxsize=10000)
def _espeak(text, language):
    # Through stdin, because Windows breaks umlauts in arguments. Without the line break, the last letter is lost
    result = subprocess.run(["espeak-ng", "-q", "-b", "1", "--ipa=1", "-v", ESPEAK_LANGUAGES[language], "--stdin"],
                            input=(text + "\n").encode("utf-8"), capture_output=True, check=True)
    sounds = " ".join(result.stdout.decode("utf-8").split())
    return re.sub(r"\(.+?\)", "", sounds).replace("_", "")  # Without marks such as (en) for foreign words


def to_phonemes(text):
    result = ""
    for language, part in split_languages(text):
        for number, piece in enumerate(PUNCTUATION.split(part)):
            if number % 2:
                result = result.rstrip() + piece + " "  # Punctuation is kept, it makes the pauses
            elif piece:
                result += _espeak(piece, language) + " "
    return result.strip()
