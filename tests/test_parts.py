import json

from conftest import ROOT, pdf


def test_documents_count_and_cache(tmp_path, web):
    from ovos_skill_build_buddy.documents import Documents
    d = Documents(tmp_path, get=web)
    assert d.pages(d.fetch("https://x/7.pdf")) == 7
    d.fetch("https://x/7.pdf")
    assert web.asked == ["https://x/7.pdf"]


def test_picture_or_none(tmp_path):
    from ovos_skill_build_buddy.documents import Documents
    picture = Documents.picture(pdf(2), 2, width=100)
    if Documents.can_draw():
        assert picture.startswith("data:image/jpeg;base64,")
    else:
        assert picture is None


def test_builds_are_kept(tmp_path):
    from ovos_skill_build_buddy.builds import Builds
    b = Builds(tmp_path, clock=iter(range(100)).__next__)
    build = b.start("toys", {"id": "1", "name": "Billy"}, [{"url": "u", "pages": 3}])
    b.move(build, 1)
    again = Builds(tmp_path)
    assert again.current()["page"] == 2
    assert again.move(again.current(), 5) == "end"


def test_choice_and_numbers():
    from ovos_skill_build_buddy import choice, number_in, words
    w = words("en-US")
    assert choice("the second one", ["a", "b"], w) == 1
    assert choice("the last", ["a", "b", "c"], w) == 2
    assert choice("number one", ["a", "b"], w) == 0
    assert choice("the corner", ["Billy", "Billy corner"], w) == 1
    assert choice("whatever", ["a", "b"], w) is None
    assert number_in("go to page twelve", w) == 12
    assert number_in("page 7", w) == 7
    assert number_in("danish words", words("da-DK")) is None


def test_skill_json_everywhere():
    for f in (ROOT / "locale").glob("*/skill.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        assert data["skill_id"] == "ovos-skill-build-buddy.emkay-voice" and data["examples"]
