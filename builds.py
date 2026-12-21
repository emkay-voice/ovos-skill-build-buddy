"""The builds you have going: which product, its documents, and the page you
got to – kept on the device, so a big build can wait until tomorrow."""
import json
import time
from pathlib import Path


class Builds:
    def __init__(self, folder, clock=time.time):
        self.path = Path(folder) / "builds.json"
        self.clock = clock
        self.items = {}
        if self.path.exists():
            try:
                self.items = json.loads(self.path.read_text(encoding="utf-8"))
            except ValueError:
                self.items = {}

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=1), encoding="utf-8")

    @staticmethod
    def key(source, product_id):
        return f"{source}:{product_id}"

    def start(self, source, product, docs):
        """A build, new or the one already going for this product. docs: [{"url", "title", "pages"}]."""
        k = self.key(source, product["id"])
        build = self.items.get(k)
        if not build or build.get("finished"):
            build = {"source": source, "id": product["id"], "name": product["name"],
                     "image": product.get("image"), "docs": docs, "doc": 0, "page": 1, "finished": False}
        build["seen"] = self.clock()
        self.items[k] = build
        self._save()
        return build

    def current(self):
        """The build last worked on, if it isn't finished."""
        going = [b for b in self.items.values() if not b.get("finished")]
        return max(going, key=lambda b: b.get("seen", 0), default=None)

    def going(self):
        return sorted((b for b in self.items.values() if not b.get("finished")),
                      key=lambda b: -b.get("seen", 0))

    def move(self, build, step):
        """Turn `step` pages (+1 next, -1 back), across booklets. Returns "moved", "start" or "end"."""
        doc, page = build["doc"], build["page"] + step
        while page > build["docs"][doc]["pages"]:
            if doc + 1 >= len(build["docs"]):
                return "end"
            page -= build["docs"][doc]["pages"]
            doc += 1
        while page < 1:
            if doc == 0:
                return "start"
            doc -= 1
            page += build["docs"][doc]["pages"]
        build["doc"], build["page"] = doc, page
        self.touch(build)
        return "moved"

    def goto(self, build, page):
        """Go to page `page` of the booklet you're in. False if there's no such page."""
        if not 1 <= page <= build["docs"][build["doc"]]["pages"]:
            return False
        build["page"] = page
        self.touch(build)
        return True

    def finish(self, build):
        build["finished"] = True
        self.touch(build)

    def touch(self, build):
        build["seen"] = self.clock()
        self.items[self.key(build["source"], build["id"])] = build
        self._save()
