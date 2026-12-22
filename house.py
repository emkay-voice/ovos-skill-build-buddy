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

"""Build Buddy with a house: what a browser can't do, borrowed from one that can.

LEGO's and IKEA's sites don't let a web page read their instructions, so an
Emkay in a browser can't find or draw them. Emkay Home (or any OpenVoiceOS with
Build Buddy and its sources) can. It answers three questions on the bus, and
ovos-PHAL-plugin-peers carries them between the devices (its offer
`ovos.build_buddy`, only to read). The build itself, and the page you got to,
stay on the Emkay.

    ovos.build_buddy.source.find  {query, lang}                -> {products: [{source, id, name, image}]}
    ovos.build_buddy.source.open  {source, id, name?, lang}    -> {name, image, docs: [{title, pages}], warnings}
    ovos.build_buddy.source.page  {source, id, doc, page, part, lang} -> {type, part, parts, data}

A page is a JPEG in parts small enough for a WebRTC data channel (64 KB a
message at most), and the PDF stays with the lender.
"""
from ovos_bus_client.message import Message

NS = "ovos.build_buddy"
FIND, OPEN, PAGE = (f"{NS}.source.{x}" for x in ("find", "open", "page"))
#: characters of base64 in one message
PART = 40000


def lent(status):
    """Does this device borrow the instructions from another? From ovos.peers.get's answer."""
    b = (status or {}).get("borrowing") or []
    return NS in b if isinstance(b, dict) else any((x.get("ns") if isinstance(x, dict) else x) == NS for x in b)


class House:
    """Asking the one that can."""

    def __init__(self, bus):
        self.bus = bus

    def _ask(self, kind, timeout, **data):
        answer = self.bus.wait_for_response(Message(kind, data), f"{kind}.response", timeout=timeout)
        data = (answer.data if answer else None) or {}
        return {} if data.get("error") else data

    def there(self):
        answer = self.bus.wait_for_response(Message("ovos.peers.get"), "ovos.peers.get.response", timeout=2)
        return lent(answer.data if answer else None)

    def find(self, query, lang):
        """The products that fit, or None when the house can't be reached."""
        return self._ask(FIND, 45, query=query, lang=lang).get("products")

    def open(self, source, product_id, lang, name=""):
        return self._ask(OPEN, 100, source=source, id=product_id, name=name, lang=lang)

    def page(self, source, product_id, doc, page, lang):
        """The page as a data URL, or None."""
        data, part, parts, kind = "", 0, 1, ""
        while part < parts:
            got = self._ask(PAGE, 60, source=source, id=product_id, doc=doc, page=page, part=part, lang=lang)
            if not got.get("data"):
                return None
            data += got["data"]
            parts, kind = got["parts"], got["type"]
            part += 1
        return f"data:{kind};base64,{data}"


class Lender:
    """Answering, on a device that can. `sources` and `documents` are Build Buddy's own."""

    def __init__(self, sources, documents, log):
        self.sources, self.documents, self.log = sources, documents, log
        self._docs = {}       # (source, id, lang) -> the instructions, as open() found them
        self._drawn = {}      # the page being sent, in one piece: its parts are asked for one by one

    def find(self, data):
        query, lang, out = str(data.get("query") or "").strip(), data.get("lang") or "en-US", []
        for name, source in (self.sources.items() if query else ()):
            try:
                out += [{"source": name, "id": p["id"], "name": p["name"], "image": p.get("image") or ""}
                        for p in source.find(query, lang)[:3]]
            except Exception as e:
                self.log.warning(f"{name}: {e}")
        return {"products": out}

    def _instructions(self, name, product_id, lang):
        key = (name, product_id, lang)
        if key not in self._docs:
            self._docs[key] = self.sources[name].instructions(product_id, lang)
        return self._docs[key]

    def open(self, data):
        name, product_id, lang = data.get("source"), str(data.get("id") or ""), data.get("lang") or "en-US"
        if name not in self.sources or not product_id:
            return {"error": "no_source"}
        try:
            source = self.sources[name]
            product = source.get(product_id, lang) or {"name": str(data.get("name") or product_id)}
            docs = self._instructions(name, product_id, lang)
            if not docs:
                return {"error": "no_instructions"}
            pages = [self.documents.pages(self.documents.fetch(d["url"])) for d in docs]
            text = self.documents.first_pages_text(self.documents.fetch(docs[0]["url"]))
            return {"name": product["name"], "image": product.get("image") or "",
                    "docs": [{"title": d.get("title", ""), "pages": n} for d, n in zip(docs, pages)],
                    "warnings": source.warnings(text, lang)[:3]}
        except Exception as e:
            self.log.warning(f"{name} {product_id}: {e}")
            return {"error": "cant_fetch"}

    def page(self, data):
        name, product_id, lang = data.get("source"), str(data.get("id") or ""), data.get("lang") or "en-US"
        try:
            doc, page, part = int(data.get("doc") or 0), int(data.get("page") or 1), int(data.get("part") or 0)
            key = (name, product_id, lang, doc, page)
            if key not in self._drawn:
                docs = self._instructions(name, product_id, lang)
                drawn = self.documents.picture(self.documents.fetch(docs[doc]["url"]), page)
                if not drawn:
                    return {"error": "cant_draw"}
                self._drawn = {**dict(list(self._drawn.items())[-3:]), key: drawn}
            kind, body = self._drawn[key][len("data:"):].split(";base64,", 1)
            parts = -(-len(body) // PART)
            if not 0 <= part < parts:
                return {"error": "no_page"}
            return {"type": kind, "part": part, "parts": parts, "data": body[part * PART:(part + 1) * PART]}
        except Exception as e:
            self.log.warning(f"{name} {product_id}: {e}")
            return {"error": "no_page"}
