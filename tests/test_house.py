"""A page turned by a real "next" on the bus, a build in each room, and the instructions borrowed from a house."""
import base64
import logging

import pytest
from ovos_bus_client.message import Message

import ovos_skill_build_buddy as bb
from conftest import FakeSource, names
from ovos_skill_build_buddy.documents import Documents
from ovos_skill_build_buddy.house import FIND, NS, OPEN, PAGE, PART, House, Lender, lent


def ping(skill, utterance, session="kitchen"):
    """What ovos-core asks before it gives a sentence to a skill that is active, both ways it does: to all, and
    (ovos-workshop before 9) to each skill."""
    skill.bus.sent.clear()
    for kind in ("ovos.converse.ping", f"{skill.skill_id}.converse.ping"):
        skill.bus.emit(Message(kind, {"utterances": [utterance], "lang": "en-US"}, {"session": {
            "session_id": session, "converse_handlers": [{"skill_id": skill.skill_id, "activated_at": 9e9}]}}))
    heard = [m.data.get("result", m.data.get("can_handle")) for m in skill.bus.sent if m.msg_type.endswith("converse.pong")]
    assert heard, "no answer"
    return any(heard)


def test_ovos_core_is_told_that_next_is_for_us(skill):
    assert ping(skill, "next") is False            # nothing open
    skill.handle_build(Message("test", {"thing": "set 10266"}))
    skill._rooms["kitchen"] = skill._rooms["default"]
    assert ping(skill, "next") is True
    assert ping(skill, "play some jazz") is False


def test_a_build_in_each_room(skill, monkeypatch):
    room = {"id": "kitchen"}
    monkeypatch.setattr(bb.SessionManager, "get", staticmethod(lambda *a: type("S", (), {"session_id": room["id"]})))
    skill.handle_build(Message("test", {"thing": "set 10266"}))
    room["id"] = "bedroom"
    assert skill.open is None
    skill.handle_build(Message("test", {"thing": "billy corner"}))
    skill.command("next")
    assert (skill.open["name"], skill.open["page"]) == ("Billy corner", 2)
    room["id"] = "kitchen"
    assert (skill.open["name"], skill.open["page"]) == ("Lunar Lander", 1)


class Far(FakeSource):
    browser_can_fetch = False


@pytest.fixture
def borrowed(skill, web, tmp_path, monkeypatch):
    """The skill in a browser, and a house that has the sources."""
    lender = Lender({"toys": Far()}, Documents(tmp_path / "house", get=web), logging.getLogger())
    big = "data:image/jpeg;base64," + base64.b64encode(b"x" * PART * 2).decode()
    lender.documents.picture = lambda data, page: big
    asked = []

    class Bus:
        there = True

        def wait_for_response(self, message, answer, timeout):
            asked.append(message.msg_type)
            if message.msg_type == "ovos.peers.get":
                return Message(answer, {"borrowing": {NS: "the house"} if self.there else {}})
            return Message(answer, {FIND: lender.find, OPEN: lender.open, PAGE: lender.page}[message.msg_type](message.data))
    monkeypatch.setattr(bb, "IN_BROWSER", True)
    skill.sources = {}
    skill.house = House(Bus())
    skill.shown = []
    skill.gui.show_page = lambda name, *a, **k: skill.shown.append(skill.gui.get("image"))
    return skill, asked, big


def test_the_house_finds_and_draws(borrowed):
    skill, asked, big = borrowed
    skill.handle_build(Message("test", {"thing": "set 10266"}))
    assert "found" in names(skill) and skill.spoken == ["Fasten it to the wall."]
    assert skill.shown == [big] and asked.count(PAGE) == 3        # in parts a data channel takes
    for _ in range(3):
        skill.command("next")
    assert (skill.open["doc"], skill.open["page"]) == (1, 1) and len(skill.shown) == 4


def test_bricks_offer_is_built_with_the_house(borrowed):
    skill, _, big = borrowed
    skill.handle_offer(Message("o", {"source": "toys", "id": "10266", "name": "Lunar Lander"}))
    skill.handle_build_it(Message("test"))
    assert skill.open["name"] == "Lunar Lander" and skill.shown == [big]


def test_without_a_house_it_says_so(borrowed):
    skill, asked, _ = borrowed
    skill.house.bus.there = False
    skill.sources = {"toys": Far()}
    skill.handle_build(Message("test", {"thing": "set 10266"}))
    assert names(skill) == ["cant_fetch_here"] and PAGE not in asked and OPEN not in asked


def test_a_house_that_goes_away_doesnt_lose_the_build(borrowed):
    skill, _, _ = borrowed
    skill.handle_build(Message("test", {"thing": "set 10266"}))
    skill.house.bus = type("Gone", (), {"wait_for_response": lambda self, m, a, timeout: None})()
    skill.command("next")
    assert skill.open["page"] == 2 and names(skill)[-1] == "page"        # says the page number instead


def test_a_house_that_cant_be_reached_isnt_a_product_that_isnt_there(borrowed):
    skill, _, _ = borrowed
    skill.house.find = lambda *a: None
    skill.handle_build(Message("test", {"thing": "set 10266"}))
    assert names(skill) == ["cant_fetch"]


def test_what_a_lender_answers():
    lender = Lender({"toys": Far()}, None, logging.getLogger())
    assert lender.find({}) == {"products": []}          # peers' probe: it is here
    assert lender.open({"source": "other", "id": "1"}) == {"error": "no_source"}
    assert lender.page({"source": "toys", "id": "1"})["error"]
    assert lent({"borrowing": {NS: "x"}}) and not lent({"borrowing": {}}) and not lent(None)
