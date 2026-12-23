"""Shared fixtures. The package is installed (pip install -e .), so it is
imported as ovos_skill_build_buddy. A fake source and PDFs made with pypdf,
so no test needs the network."""
import io
import itertools
import os
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="build-buddy-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]
_ids = itertools.count(1)


def pdf(pages):
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(width=200, height=200)
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


class Answer:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass


class Web:
    """Answers the fake PDF addresses: https://x/<pages>.pdf has that many pages."""

    def __init__(self):
        self.asked = []
        self.down = False

    def __call__(self, url, timeout=None):
        if self.down:
            raise ConnectionError("offline")
        self.asked.append(url)
        return Answer(pdf(int(url.rsplit("/", 1)[1].split(".")[0])))


class FakeSource:
    name = "toys"
    browser_can_fetch = True
    products = {"1": {"id": "1", "name": "Billy", "image": "https://x/billy.jpg"},
                "2": {"id": "2", "name": "Billy corner", "image": ""},
                "10266": {"id": "10266", "name": "Lunar Lander", "image": ""}}
    docs = {"1": [{"url": "https://x/4.pdf"}], "2": [{"url": "https://x/2.pdf"}],
            "10266": [{"url": "https://x/3.pdf"}, {"url": "https://x/5.pdf"}]}

    def find(self, query, lang):
        import re
        q = query.lower()
        numbers = re.findall(r"\d+", q)
        return [p for p in self.products.values() if p["id"] in numbers or (not numbers and p["name"].lower().startswith(q))]

    def get(self, pid, lang):
        return self.products.get(pid)

    def instructions(self, pid, lang):
        return [dict(d) for d in self.docs.get(pid, [])]

    def warnings(self, text, lang):
        return ["Fasten it to the wall."]


@pytest.fixture
def web():
    return Web()


@pytest.fixture
def skill(tmp_path, web):
    from ovos_utils.fakebus import FakeBus
    from ovos_skill_build_buddy import BuildBuddySkill
    from ovos_skill_build_buddy.builds import Builds
    from ovos_skill_build_buddy.documents import Documents
    BuildBuddySkill.__del__ = lambda self: None
    BuildBuddySkill.lang = property(lambda self: getattr(self, "_test_lang", "en-US"),
                                    lambda self, value: setattr(self, "_test_lang", value))
    bus = FakeBus()
    bus.sent = []
    original_emit = bus.emit

    def emit(message):
        bus.sent.append(message)
        return original_emit(message)
    bus.emit = emit
    s = BuildBuddySkill(bus=bus, skill_id=f"ovos-skill-build-buddy.test{next(_ids)}")
    s.sources = {"toys": FakeSource()}
    s.documents = Documents(tmp_path, get=web)
    s.builds = Builds(tmp_path)
    s.said, s.spoken, s.replies, s.pages = [], [], [], []
    s.speak_dialog = lambda name, data=None, *a, **k: s.said.append((name, data or {}))
    s.speak = lambda text, *a, **k: s.spoken.append(text)
    s.get_response = lambda dialog="", *a, **k: (s.said.append((dialog, {})), s.replies.pop(0) if s.replies else None)[1]
    s.gui.show_page = lambda name, *a, **k: s.pages.append(name)
    s.gui.release = lambda *a, **k: None
    s.activate = lambda *a, **k: None
    yield s
    s.shutdown()


def names(skill):
    return [n for n, _ in skill.said]
