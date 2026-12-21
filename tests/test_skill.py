import json

import pytest
from ovos_bus_client.message import Message

from conftest import LANGS, ROOT, names


def say(skill, utterance, lang="en-US"):
    skill.lang = lang
    return Message("recognizer_loop:utterance", {"utterances": [utterance], "lang": lang})


def build(skill, thing, lang="en-US"):
    skill.lang = lang
    skill.handle_build(Message("test", {"thing": thing, "lang": lang}))


def test_one_hit_starts_at_page_one(skill):
    build(skill, "set 10266")
    assert "found" in names(skill)
    assert skill.open["name"] == "Lunar Lander" and skill.open["page"] == 1
    assert dict(skill.said)["found"]["pages"] == 8
    assert skill.spoken == ["Fasten it to the wall."]


def test_warnings_can_be_turned_off(skill):
    skill.settings["read_warnings"] = False
    build(skill, "set 10266")
    assert skill.spoken == []


def test_several_hits_ask_which_one(skill):
    skill.replies = ["the second"]
    build(skill, "billy")
    assert "SYSTEM_select" in skill.pages
    assert skill.open["name"] == "Billy corner"


def test_a_tap_picks_one(skill):
    build(skill, "billy")   # no answer
    assert "not_chosen" in names(skill) and skill.open is None
    skill.handle_interaction(Message("gui.interaction", {"namespace": skill.skill_id, "event": "select",
                                                         "data": {"value": "0"}}))
    assert skill.open["name"] == "Billy"


def test_not_found(skill):
    build(skill, "piano")
    assert names(skill) == ["not_found"]


def test_turning_pages_across_booklets(skill):
    build(skill, "set 10266")
    for _ in range(3):
        assert skill.converse(say(skill, "next page"))
    assert (skill.open["doc"], skill.open["page"]) == (1, 1)
    assert "booklet" in names(skill)
    skill.converse(say(skill, "back"))
    assert (skill.open["doc"], skill.open["page"]) == (0, 3)


def test_back_on_first_page(skill):
    build(skill, "set 10266")
    skill.converse(say(skill, "go back"))
    assert names(skill)[-1] == "first_page"


def test_go_to_page(skill):
    build(skill, "set 10266")
    skill.converse(say(skill, "go to page 3"))
    assert skill.open["page"] == 3
    skill.converse(say(skill, "go to page 30"))
    assert names(skill)[-1] == "no_such_page"


def test_next_page_is_not_goto(skill):
    build(skill, "set 10266")
    assert skill._command_in("next page") == "next"
    assert skill._command_in("page 2") == "goto"


def test_last_page_finishes(skill):
    build(skill, "billy corner")
    skill.converse(say(skill, "next"))
    skill.converse(say(skill, "next"))
    assert names(skill)[-1] == "finished" and skill.open is None
    assert skill.builds.current() is None


def test_nothing_open_nothing_heard(skill):
    assert not skill.can_converse(say(skill, "next"))
    build(skill, "set 10266")
    assert skill.can_converse(say(skill, "next"))
    assert not skill.can_converse(say(skill, "what's the weather"))


def test_break_and_continue(skill):
    build(skill, "set 10266")
    skill.converse(say(skill, "next"))
    skill.converse(say(skill, "take a break"))
    assert skill.open is None and names(skill)[-1] == "paused"
    skill.handle_resume(Message("test", {}))
    assert skill.open["page"] == 2 and "resume" in names(skill)


def test_starting_again_goes_on_where_you_were(skill):
    build(skill, "set 10266")
    skill.converse(say(skill, "next"))
    skill.open = None
    build(skill, "set 10266")
    assert skill.open["page"] == 2 and "resume" in names(skill)


def test_what_am_i_building(skill):
    skill.handle_building(Message("test", {}))
    assert names(skill) == ["nothing_building"]
    build(skill, "set 10266")
    skill.said.clear()
    skill.handle_building(Message("test", {}))
    assert skill.said == [("building", {"count": 1, "names": "Lunar Lander"})]


def test_offer_then_build_it(skill):
    skill.bus.emit(Message("ovos.build_buddy.offer", {"source": "toys", "id": "1", "name": "Billy"}))
    skill.handle_build_it(Message("test", {}))
    assert skill.open["name"] == "Billy"


def test_build_it_without_offer(skill):
    skill.handle_build_it(Message("test", {}))
    assert names(skill) == ["build_what"]


def test_start_message_answers(skill):
    skill.bus.emit(Message("ovos.build_buddy.start", {"source": "toys", "id": "1"}))
    answer = [m for m in skill.bus.sent if m.msg_type == "ovos.build_buddy.start.response"]
    assert answer and answer[-1].data["started"] is True
    skill.bus.emit(Message("ovos.build_buddy.start", {"source": "nope", "id": "1"}))
    answer = [m for m in skill.bus.sent if m.msg_type == "ovos.build_buddy.start.response"]
    assert answer[-1].data["started"] is False


def test_offline(skill, web):
    web.down = True
    build(skill, "set 10266")
    assert names(skill)[-1] == "cant_fetch" and skill.open is None


def test_no_sources(skill):
    skill.sources = {}
    build(skill, "billy")
    assert names(skill) == ["no_sources"]


@pytest.mark.parametrize("lang", LANGS)
def test_commands_in_every_language(skill, lang):
    build(skill, "set 10266", lang)
    w = json.loads((ROOT / "locale" / lang / "words.json").read_text(encoding="utf-8"))
    nxt = (ROOT / "locale" / lang / "next.voc").read_text(encoding="utf-8").splitlines()[1]
    assert skill._command_in(nxt) == "next", nxt
    goto = (ROOT / "locale" / lang / "goto.voc").read_text(encoding="utf-8").splitlines()[0]
    assert skill._command_in(f"{goto} 3") == "goto"
    assert w["numbers"] and w["ordinals"]


@pytest.mark.parametrize("lang", LANGS)
def test_every_dialog_in_every_language(lang):
    en = {p.name for p in (ROOT / "locale" / "en-US").iterdir()}
    have = {p.name for p in (ROOT / "locale" / lang).iterdir()}
    assert en == have
    for f in (ROOT / "locale" / "en-US").glob("*.dialog"):
        braces = sorted(set(__import__("re").findall(r"{\w+}", f.read_text())))
        other = (ROOT / "locale" / lang / f.name).read_text(encoding="utf-8")
        assert all(b in other for b in braces), (lang, f.name)


def test_bricks_build_hint_reaches_build_buddy():
    """Bricks says "help me build set {num}" – Build Buddy's build intent must take it."""
    bricks = ROOT.parent / "ovos-skill-bricks" / "locale"
    if not bricks.exists():
        pytest.skip("ovos-skill-bricks isn't next to this repo")
    from padacioso import IntentContainer
    for lang in LANGS:
        hint = (bricks / lang / "build_hint.dialog").read_text(encoding="utf-8").splitlines()[0]
        hint = hint.split(":")[-1].strip().rstrip(".").lower().replace("{num}", "31062").replace(",", "")
        c = IntentContainer()
        c.add_intent("build", (ROOT / "locale" / lang / "build.intent").read_text(encoding="utf-8").splitlines())
        match = c.calc_intent(hint)
        assert match and match.get("name") == "build" and "31062" in match["entities"]["thing"], (lang, hint)
