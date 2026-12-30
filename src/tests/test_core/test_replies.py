import re

import pytest

from jarvis import replies
from jarvis.Jarvis import jarvis

ALL = {name: value for name, value in vars(replies).items() if name.isupper()}
VALUES = {"percent": 30, "color": "Red", "name": "Hello by Adele", "time": "7 40", "now": "3 degrees",
          "highest": "8", "feels": "1 degree", "what": "rain", "chance": 70, "when": "mostly around 4",
          "title": "Zahnarzt."}


@pytest.mark.parametrize("name", ALL)
def test_variants_are_random_but_never_repeated(spoken, name):
    variants = ALL[name]
    assert len(set(variants)) == len(variants) >= 5
    for _ in range(300):
        jarvis.say(variants, **VALUES)
    assert set(spoken) == {variant.format(**VALUES) for variant in variants}
    assert all(first != second for first, second in zip(spoken, spoken[1:]))


@pytest.mark.parametrize("name", ALL)
def test_variants_say_the_same_values(name):
    assert len({frozenset(re.findall(r"{(\w+)}", variant)) for variant in ALL[name]}) == 1


def test_other_requests_in_between_do_not_matter(spoken):
    for _ in range(100):
        jarvis.say(replies.STOP)
        jarvis.say(replies.SKIP)
    assert all(first != second for first, second in zip(spoken[::2], spoken[2::2]))


def test_single_texts(spoken):
    jarvis.say("Is {this} fine?")
    jarvis.say(("Only one.",))
    jarvis.say(("Only one.",))
    assert spoken == ["Is {this} fine?", "Only one.", "Only one."]


def test_names_with_braces(spoken):
    jarvis.say(replies.PLAY_SONG, name="{x} by {}")
    assert "{x} by {}" in spoken[0]
