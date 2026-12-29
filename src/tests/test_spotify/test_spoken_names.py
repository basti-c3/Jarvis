import pytest

from jarvis.spotify.spoken_names import say_title


@pytest.mark.parametrize(
    "title, artist, expected",
    [
        ("Titanium (feat. Sia)", "David Guetta", "Titanium by David Guetta"),
        ("Bohemian Rhapsody - Remastered 2011", "Queen", "Bohemian Rhapsody by Queen"),
        ("Back In Black", "AC/DC", "Back In Black by AC DC"),
        ("(I Can't Get No) Satisfaction", "The Rolling Stones", "Satisfaction by The Rolling Stones"),
        ("(Intro)", "Adele", "Intro by Adele"),
        ("Die Young", "Kesha", "Die Young by Kesha"),
        ("Ich lieb dich, ich lieb dich nicht", "Nina Chuba", "[de]Ich lieb dich, ich lieb dich nicht[/de] by [de]Nina Chuba[/de]"),
        ("Westerland", "Die Ärzte", "Westerland by [de]Die Ärzte[/de]"),
        ("Déjà Vu", "Beyoncé", "Déjà Vu by Beyoncé"),
        ("Hello", None, "Hello"),
        ("夜に駆ける", "YOASOBI", None),
        ("Группа крови", "Kino", None),
        ("???", "Someone", None),
    ]
)
def test_title(title, artist, expected):
    assert say_title(title, artist) == expected
