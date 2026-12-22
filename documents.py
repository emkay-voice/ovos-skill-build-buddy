"""Instruction PDFs: fetched once and kept on the device, counted and read with
pypdf (pure Python, so it works in a browser too), and a page drawn as a
picture with pypdfium2 where it is installed (a normal OpenVoiceOS)."""
import base64
import hashlib
import io
from pathlib import Path

try:
    import pypdfium2
    import PIL.Image  # noqa: F401 – pypdfium2 hands pages over as Pillow images
except ImportError:          # e.g. Emkay in a browser: no drawing, Build Buddy says the page number
    pypdfium2 = None


class Documents:
    def __init__(self, folder, get=None):
        self.folder = Path(folder) / "instructions"
        if get is None:
            import requests
            get = requests.get
        self._get = get

    def path(self, url):
        return self.folder / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".pdf")

    def fetch(self, url):
        """The PDF's bytes, from the device if it was fetched before."""
        local = self.path(url)
        if local.exists():
            return local.read_bytes()
        r = self._get(url, timeout=120)
        r.raise_for_status()
        data = r.content
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(data)
        return data

    @staticmethod
    def pages(data):
        from pypdf import PdfReader
        return len(PdfReader(io.BytesIO(data)).pages)

    @staticmethod
    def first_pages_text(data, pages=3):
        """The text of the first few pages – where makers put their warnings
        (IKEA's are on page 2, in every language)."""
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(data))
            return "\n".join(page.extract_text() or "" for page in reader.pages[:pages])
        except Exception:
            return ""

    @staticmethod
    def can_draw():
        return pypdfium2 is not None

    @staticmethod
    def picture(data, page, width=1000):
        """Page `page` (1-based) as a JPEG data URL, or None where pages can't be drawn.
        A drawing on white paper is a fifth of the size it is as PNG, and it may have
        to cross the network to a screen."""
        if pypdfium2 is None:
            return None
        pdf = pypdfium2.PdfDocument(data)
        try:
            p = pdf[page - 1]
            scale = width / p.get_width()
            image = p.render(scale=scale).to_pil()
            out = io.BytesIO()
            image.convert("RGB").save(out, format="JPEG", quality=85)
            return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
        finally:
            pdf.close()
