"""Sources of instructions: plugins, found through the entry point group
`ovos.build_buddy.source` (see SPEC.md). Build Buddy itself knows nothing about
LEGO or IKEA – a source finds a product and hands back its instructions."""
from importlib.metadata import entry_points

GROUP = "ovos.build_buddy.source"


class BuildSource:
    """What a source plugin implements. Subclass it, or just have the same methods."""

    #: a short, unique name: "lego", "ikea"
    name = ""
    #: can a browser (Emkay) fetch the instruction PDFs? If not, Build Buddy says so there
    browser_can_fetch = True

    def find(self, query: str, lang: str) -> list:
        """Products matching what was said – a name ("billy") or a number ("10266").
        Each: {"id", "name", "image"?}. Best first; [] if none."""
        return []

    def get(self, product_id: str, lang: str):
        """One product by its id, as find() gives them, or None."""
        return None

    def instructions(self, product_id: str, lang: str) -> list:
        """The instruction documents, in order: [{"url", "title"?}]."""
        return []

    def warnings(self, first_page_text: str, lang: str) -> list:
        """Safety warnings to say before starting, taken from the text of the first
        page of the first document, in the user's language. [] if none."""
        return []


def load_sources():
    """Every installed source, by name."""
    found = {}
    for ep in entry_points(group=GROUP):
        try:
            source = ep.load()()
        except Exception:
            continue
        if getattr(source, "name", ""):
            found[source.name] = source
    return found
