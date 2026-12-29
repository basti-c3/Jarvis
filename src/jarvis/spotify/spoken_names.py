"""Turns the names of songs and artists into text that Jarvis can say."""
import re

# Only words that are rare in English titles, so not "die", "was" or "war"
GERMAN_WORDS = set("""ich du dich dir mich mir mein meine dein deine wir uns ihr euch der das ein eine einen einem einer
und oder aber nicht kein keine nur noch auch ist bist sind wird mit ohne für auf aus bei nach von vom zu zum zur über
unter durch wenn wie wo warum immer nie heute morgen nacht liebe leben herz welt haus wein mann frau junge jahre tage
zeit wieder alles nichts einmal""".split())
ADDITIONS = re.compile(r"\s*[(\[].*?[)\]]|\s+[-–—]\s.*$")  # "Hello (feat. Adele)", "Hello - Remastered 2011"


def _clean(name):
    cleaned = ADDITIONS.sub("", name).strip() or re.sub(r"[()\[\]]", "", name)
    return " ".join(re.sub(r"[/_*\"„“”«»\[\]]", " ", cleaned).split())


def _is_german(name):
    return bool(re.search("[äöüß]", name.lower())) or not GERMAN_WORDS.isdisjoint(re.findall(r"\w+", name.lower()))


def _is_readable(name):
    """The voice knows no Japanese or Cyrillic letters, for example."""
    return bool(re.search(r"\w", name)) and not re.search(r"[^\W\d_\u0000-\u024F]", name)


def say_title(title, artist=None):
    """'Haus am See (Live)', 'Peter Fox' --> '[de]Haus am See[/de] by [de]Peter Fox[/de]'. None if it cannot be said."""
    names = [_clean(name) for name in (title, artist) if name]
    if not names or not all(_is_readable(name) for name in names):
        return None
    title_is_german = _is_german(names[0])
    return " by ".join(f"[de]{name}[/de]" if title_is_german or _is_german(name) else name for name in names)
