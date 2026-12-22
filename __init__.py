# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Build Buddy – turns the pages of picture instructions while your hands are busy.

"Help me build set 10266", "help me build a Billy": Build Buddy asks its
sources (plugins: LEGO, IKEA …, see SPEC.md) for the product, fetches the
instruction PDFs and shows one page at a time. While a build is open,
"next", "back", "go to page 12", "which page?" and "take a break" go to Build
Buddy first (converse), so they don't start music or anything else. Safety
warnings in the instructions (fasten the bookcase to the wall) are said
before the first page. Builds are remembered: "let's continue" goes back to
the page you got to.

Pages are drawn with pypdfium2 where it is installed (a normal OpenVoiceOS);
elsewhere Build Buddy says the page number and shows the product. Other
skills start a build with ovos.build_buddy.start, or offer one with
ovos.build_buddy.offer ("help me build it" then starts it) – Bricks does,
after "what can I build?". Made for Emkay, works on any OpenVoiceOS.
"""
import json
import re
import sys
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_bus_client.session import SessionManager
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills.converse import ConversationalSkill

from .builds import Builds
from .documents import Documents
from .house import FIND, OPEN, PAGE, House, Lender
from .sources import load_sources

LOCALE = Path(__file__).resolve().parent / "locale"
#: "goto" first, and only with a number in it – "next page" is next, "go to page 12" is goto
COMMANDS = ("goto", "next", "back", "first", "where", "pause", "done")
IN_BROWSER = sys.platform == "emscripten"


def words(lang):
    path = LOCALE / lang / "words.json"
    if not path.exists():
        path = LOCALE / "en-US" / "words.json"
    return json.loads(path.read_text(encoding="utf-8"))


def number_in(text, lang_words):
    """A page or choice number: digits, or a number word ("twelve", "tolv")."""
    text = (text or "").lower()
    m = re.search(r"\d+", text)
    if m:
        return int(m.group(0))
    for word, value in sorted(lang_words["numbers"].items(), key=lambda kv: -len(kv[0])):
        if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text):
            return value
    return None


def choice(answer, names, lang_words):
    """Which of the products on the screen: "the second", "number two", or a word from its name."""
    text = " " + (answer or "").lower() + " "
    for phrase, n in sorted(lang_words["ordinals"].items(), key=lambda kv: -len(kv[0])):
        if re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text):
            return len(names) - 1 if n == -1 else (n - 1 if n <= len(names) else None)
    n = number_in(answer, lang_words)
    if n is not None and 1 <= n <= len(names):
        return n - 1
    said = set(re.findall(r"\w+", text))
    hits = [i for i, name in enumerate(names) if said & set(re.findall(r"\w+", name.lower()))]
    return hits[0] if len(hits) == 1 else None


def of_the_room(name):
    """What belongs to the one who asked: in a house, each Emkay has a build of its own on the screen, and
    "next" in the living room doesn't turn the page in the bedroom."""
    def get(self):
        return self._rooms.get(SessionManager.get().session_id, {}).get(name)

    def put(self, value):
        self._rooms.setdefault(SessionManager.get().session_id, {})[name] = value
    return property(get, put)


class BuildBuddySkill(ConversationalSkill):
    open = of_the_room("open")            # the build on the screen right now
    offered = of_the_room("offered")      # {"source", "id", "name"} – what "help me build it" means
    choices = of_the_room("choices")      # [(source, product)] on the screen to choose from

    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=True, requires_network=True,
            no_internet_fallback=False, no_network_fallback=False,
        )

    def initialize(self):
        self.sources = load_sources()
        self.documents = Documents(self.file_system.path)
        self.builds = Builds(self.file_system.path)
        self._rooms = {}          # session id -> what is on that screen
        self.house = House(self.bus)
        if not IN_BROWSER and self.sources:
            # others may borrow it: an Emkay in a browser can't read the makers' sites (house.py)
            lender = Lender(self.sources, self.documents, self.log)
            for kind, answer in ((FIND, lender.find), (OPEN, lender.open), (PAGE, lender.page)):
                self.add_event(kind, lambda m, answer=answer: self.bus.emit(m.response(answer(m.data or {}))))
        self.add_event("ovos.build_buddy.offer", self.handle_offer)
        self.add_event("ovos.build_buddy.start", self.handle_start_message)
        self.add_event("gui.interaction", self.handle_interaction)
        self.add_event(f"{self.skill_id}.select", self.handle_tapped)

    @property
    def words(self):
        return words(self.lang)

    # ---- starting a build -----------------------------------------------------

    @intent_handler("build.intent")
    def handle_build(self, message):
        thing = (message.data.get("thing") or message.data.get("number") or "").strip()
        here = {n: s for n, s in self.sources.items() if self._can_fetch(s)}
        borrow = not here and self.house.there()
        if not self.sources and not borrow:
            self.speak_dialog("no_sources")
            return
        hits = []
        if borrow:
            found = self.house.find(thing, self.lang)
            if found is None:
                self.speak_dialog("cant_fetch", {"name": thing})
                return
            hits = [(p["source"], p) for p in found]
        for name, source in ({} if borrow else self.sources).items():
            try:
                hits += [(name, p) for p in source.find(thing, self.lang)[:3]]
            except Exception as e:
                self.log.warning(f"{name}: {e}")
        if not hits:
            self.speak_dialog("not_found", {"thing": thing})
            return
        if len(hits) > 1:
            pick = self._choose(hits)
            if pick is None:
                return
            hits = [hits[pick]]
        self.start(*hits[0])

    @staticmethod
    def _can_fetch(source):
        return not IN_BROWSER or getattr(source, "browser_can_fetch", True)

    def _product(self, name, product_id, title=""):
        """The product from its source here; from the house, it says its name when it is opened."""
        source = self.sources.get(name)
        product = source.get(product_id, self.lang) if source and self._can_fetch(source) else None
        return product or {"id": product_id, "name": title}

    def _choose(self, hits):
        self.choices = hits
        self.gui["prompt"] = self._text("which_one")
        self.gui["items"] = [{"label": f"{i}. {p['name']}", "value": str(i - 1), "image": p.get("image") or ""}
                             for i, (_, p) in enumerate(hits, 1)]
        self.gui.show_page("SYSTEM_select", override_idle=120)
        answer = self.get_response("which_one", num_retries=1)
        picked = choice(answer, [p["name"] for _, p in hits], self.words) if answer else None
        if picked is None:
            self.speak_dialog("not_chosen")
        return picked

    def handle_interaction(self, message):
        data = message.data or {}
        if data.get("namespace") == self.skill_id and data.get("event") == "select":
            self._tapped((data.get("data") or {}).get("value"))

    def handle_tapped(self, message):
        self._tapped((message.data or {}).get("value"))

    def _tapped(self, value):
        """A tap on one of the products to choose from."""
        try:
            hit = (self.choices or [])[int(value)]
        except (TypeError, ValueError, IndexError):
            return
        self.choices = []
        self.start(*hit)

    @intent_handler("build_it.intent")
    def handle_build_it(self, message):
        if self.offered:
            offered = self.offered
            if offered["source"] in self.sources or self.house.there():
                self.start(offered["source"], self._product(offered["source"], offered["id"], offered.get("name", "")))
                return
        build = self.builds.current()
        if build:
            self._resume(build)
            return
        self.speak_dialog("build_what")

    def handle_offer(self, message):
        data = message.data or {}
        if data.get("source") and data.get("id"):
            self.offered = {"source": data["source"], "id": str(data["id"]), "name": data.get("name", "")}

    def handle_start_message(self, message):
        data = message.data or {}
        started = False
        if data.get("id") and data.get("source") and (data["source"] in self.sources or self.house.there()):
            started = self.start(data["source"], self._product(data["source"], str(data["id"]), data.get("name", "")))
        self.bus.emit(message.response({"started": bool(started)}))

    def start(self, source_name, product):
        """Fetch the instructions and show the first page (or the page you got to)."""
        source = self.sources.get(source_name)
        going = self.builds.items.get(self.builds.key(source_name, product["id"]))
        if going and not going.get("finished"):
            self._resume(going)
            return True
        if source is None or not self._can_fetch(source):
            return self._start_from_house(source_name, product)
        try:
            docs = source.instructions(product["id"], self.lang)
        except Exception as e:
            self.log.warning(f"{source_name}: {e}")
            docs = []
        if not docs:
            self.speak_dialog("no_instructions", {"name": product["name"]})
            return False
        self.speak_dialog("fetching", {"name": product["name"]})
        try:
            for doc in docs:
                doc["pages"] = self.documents.pages(self.documents.fetch(doc["url"]))
        except Exception as e:
            self.log.warning(f"fetching {product['name']}: {e}")
            self.speak_dialog("cant_fetch_here" if IN_BROWSER else "cant_fetch", {"name": product["name"]})
            return False
        warnings = []
        if self.settings.get("read_warnings", True):
            warnings = source.warnings(self.documents.first_pages_text(self.documents.fetch(docs[0]["url"])), self.lang)
        return self._begin(source_name, product, docs, warnings)

    def _start_from_house(self, source_name, product):
        """The instructions borrowed (house.py): the house finds and draws them, the build is kept here."""
        if not self.house.there():
            self.speak_dialog("cant_fetch_here", {"name": product["name"]})
            return False
        self.speak_dialog("fetching", {"name": product["name"]})
        got = self.house.open(source_name, product["id"], self.lang, product["name"])
        if not got.get("docs"):
            self.speak_dialog("cant_fetch", {"name": product["name"]})
            return False
        product = {"id": product["id"], "name": got["name"], "image": got.get("image") or product.get("image") or ""}
        docs = [{**d, "house": n} for n, d in enumerate(got["docs"])]
        return self._begin(source_name, product, docs, got.get("warnings") or [])

    def _begin(self, source_name, product, docs, warnings):
        build = self.builds.start(source_name, product, docs)
        self.speak_dialog("found", {"name": product["name"], "pages": sum(d["pages"] for d in docs),
                                    "booklets": len(docs)})
        for warning in warnings[:3] if self.settings.get("read_warnings", True) else []:
            self.speak_dialog("warning")
            self.speak(warning)
        self._open(build)
        return True

    def _picture(self, build):
        """The page as a picture: drawn here, or by the house. None if neither can right now."""
        doc = build["docs"][build["doc"]]
        try:
            if "house" in doc:
                return self.house.page(build["source"], build["id"], doc["house"], build["page"], self.lang)
            return self.documents.picture(self.documents.fetch(doc["url"]), build["page"])
        except Exception as e:
            self.log.warning(f"{build['name']}, page {build['page']}: {e}")
            return None

    # ---- the pages ------------------------------------------------------------

    def _open(self, build, say_page=False):
        self.open = build
        doc = build["docs"][build["doc"]]
        picture = self._picture(build)
        booklet = f" · {build['doc'] + 1}/{len(build['docs'])}" if len(build["docs"]) > 1 else ""
        caption = f"{build['page']} / {doc['pages']}{booklet}"
        if picture or build.get("image"):
            self.gui["image"] = picture or build["image"]
            self.gui["title"] = build["name"]
            self.gui["caption"] = caption
            self.gui["fill"] = "PreserveAspectFit"
            self.gui["background_color"] = "#ffffff"
            # the product's picture in a frame, so the face's speech bubble fits beside it (ovos-gui-web);
            # a page of the instructions fills the screen – it has to be read
            self.gui["frame"] = not picture
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
        if say_page or not picture:
            self.speak_dialog("page", {"page": build["page"], "pages": doc["pages"]})
        self._keep_listening()

    def _keep_listening(self):
        """"Next", "back" … go to Build Buddy first while a build is open."""
        try:
            self.activate()
        except Exception:
            pass

    def _resume(self, build):
        self.speak_dialog("resume", {"name": build["name"], "page": build["page"]})
        self._open(build)

    def _turn(self, step):
        build = self.open
        before = build["doc"]
        result = self.builds.move(build, step)
        if result == "end":
            self.builds.finish(build)
            self.open = None
            self.speak_dialog("finished", {"name": build["name"]})
            self.gui.release()
            return
        if result == "start":
            self.speak_dialog("first_page")
            return
        if build["doc"] != before:
            self.speak_dialog("booklet", {"booklet": build["doc"] + 1, "booklets": len(build["docs"])})
        self._open(build)

    @intent_handler("resume.intent")
    def handle_resume(self, message):
        build = self.builds.current()
        if not build:
            self.speak_dialog("nothing_building")
            return
        self._resume(build)

    @intent_handler("building.intent")
    def handle_building(self, message):
        going = self.builds.going()
        if not going:
            self.speak_dialog("nothing_building")
            return
        names = [b["name"] for b in going]
        joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {self.words['and']} " + names[-1]
        self.speak_dialog("building", {"count": len(names), "names": joined})

    # ---- what is said while a build is open -----------------------------------

    def _command_in(self, utterance):
        for name in COMMANDS:
            if name == "goto":
                if self._page_asked(utterance) is not None:
                    return name
                continue
            if self.voc_match(utterance, name):
                return name
        return None

    def _page_asked(self, utterance):
        """The page number in "go to page 12" – only a number after the words for it,
        so "en side tilbage" (one page back) isn't page 1."""
        text = (utterance or "").lower()
        for phrase in sorted(self.voc_list("goto"), key=len, reverse=True):
            m = re.search(r"(?<!\w)" + re.escape(phrase.lower()) + r"(?!\w)", text)
            if m:
                page = number_in(text[m.end():], self.words)
                if page is not None:
                    return page
        return None

    def can_converse(self, message=None):
        if not self.open or message is None:
            return False
        return any(self._command_in(u) for u in message.data.get("utterances") or [])

    def converse(self, message=None):
        if not self.open or message is None:
            return False
        for utterance in message.data.get("utterances") or []:
            command = self._command_in(utterance)
            if command:
                self.command(command, utterance)
                return True
        return False

    def command(self, command, utterance=""):
        build = self.open
        if command == "next":
            self._turn(+1)
        elif command == "back":
            self._turn(-1)
        elif command == "first":
            build["doc"], build["page"] = 0, 1
            self.builds.touch(build)
            self._open(build, say_page=True)
        elif command == "where":
            self._open(build, say_page=True)
        elif command == "goto":
            page = self._page_asked(utterance)
            if page is None or not self.builds.goto(build, page):
                self.speak_dialog("no_such_page", {"pages": build["docs"][build["doc"]]["pages"]})
            else:
                self._open(build, say_page=True)
        elif command == "done":
            self.builds.finish(build)
            self.open = None
            self.speak_dialog("finished", {"name": build["name"]})
            self.gui.release()
        elif command == "pause":
            self.open = None
            self.speak_dialog("paused", {"name": build["name"], "page": build["page"]})
            self.gui.release()

    def _text(self, dialog):
        try:
            return self.resources.render_dialog(dialog)
        except Exception:
            return ""
