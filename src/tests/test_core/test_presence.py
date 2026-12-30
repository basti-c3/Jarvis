import socket
from types import SimpleNamespace

import pytest

from jarvis import replies
from jarvis.core import presence as module
from jarvis.core.presence import Presence, is_phone_home


@pytest.fixture
def phone(monkeypatch):
    """The answers of the network. The phone is not there at first."""
    state = SimpleNamespace(is_home=False, is_known=True, route='[{"dev": "wlan0"}]', arping="ARPING 10.0.0.5", searches=0)

    def find_address(name):
        if not state.is_known:
            raise socket.gaierror("unknown name")
        return "10.0.0.5"

    def run(command, **kwargs):
        if command[0] == "ip":
            return SimpleNamespace(stdout=state.route, stderr="")
        assert command[-3:] == ["-I", "wlan0", "10.0.0.5"]
        state.searches += 1
        return SimpleNamespace(stdout=state.arping, stderr="", returncode=0 if state.is_home else 1)

    monkeypatch.setenv("PHONE_NAME", "my-phone")
    monkeypatch.setattr(module.socket, "gethostbyname", find_address)
    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module.threading, "Thread", lambda target, args, daemon: SimpleNamespace(start=lambda: target(*args)))
    return state


@pytest.fixture
def lights(monkeypatch):
    state = SimpleNamespace(are_on=True)

    def turn_off(answer):
        state.are_on = False
        module.jarvis.say(answer)

    monkeypatch.setattr(module, "mqtt_service", SimpleNamespace(is_any_light_on=lambda: state.are_on, turn_off_lights=turn_off))
    return state


def test_finds_the_phone(phone):
    assert not is_phone_home("my-phone")
    phone.is_home = True
    assert is_phone_home("my-phone")
    phone.is_known = False
    assert not is_phone_home("my-phone")


def test_no_question_if_the_phone_is_there(phone, lights):
    phone.is_home = True
    presence = Presence()
    presence.check()
    assert phone.searches == 1 and not presence.has_to_ask()


def test_asks_once_if_the_phone_is_missing(phone, lights, spoken):
    presence = Presence()
    assert not presence.has_to_ask()
    presence.check()
    assert presence.has_to_ask() and not presence.has_to_ask()
    presence.ask()
    assert spoken.is_one_of(replies.ARE_YOU_THERE)


def test_no_question_if_the_lights_are_off_again(phone, lights):
    presence = Presence()
    presence.check()
    lights.are_on = False
    assert not presence.has_to_ask()


@pytest.mark.parametrize("problem", [{"route": ""}, {"arping": ""}])
def test_no_question_if_it_cannot_be_found_out(phone, lights, problem):
    vars(phone).update(problem)
    presence = Presence()
    presence.check()
    assert not presence.has_to_ask()


def test_not_used_without_a_phone(phone, lights, monkeypatch):
    monkeypatch.setenv("PHONE_NAME", "")
    presence = Presence()
    presence.check()
    assert phone.searches == 0 and not presence.has_to_ask()


@pytest.mark.parametrize("answer", ["yes", "yes sir", "yeah", "yes [unk]", "i am here"])
def test_yes_keeps_the_lights_on_and_is_believed_for_a_while(phone, lights, spoken, monkeypatch, answer):
    presence = Presence()
    assert presence.get_end_pause(answer) is not None
    presence.answer(answer)
    assert lights.are_on and spoken.is_one_of(replies.YOU_ARE_THERE)
    presence.check()
    assert phone.searches == 0
    now = module.time.monotonic()
    monkeypatch.setattr(module.time, "monotonic", lambda: now + module.TRUST_YES + 1)
    presence.check()
    assert presence.has_to_ask()


@pytest.mark.parametrize("answer", ["", None, "no", "[unk]", "yesterday", "play some music"])
def test_lights_go_off_without_a_yes(phone, lights, spoken, answer):
    presence = Presence()
    presence.answer(answer)
    assert not lights.are_on and spoken.is_one_of(replies.NOBODY_THERE)
    presence.check()
    assert presence.has_to_ask() is False and phone.searches == 1
