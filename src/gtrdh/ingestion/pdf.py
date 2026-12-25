"""PDF: text by page, scanned pages found, nothing recognised here."""
import pypdfium2 as pdfium
import pypdfium2.raw as raw

from ..problems import Problem
from .model import Extraction, ImportRefused, TextBuilder

SCAN_MAX_CHARS = 25        # a page with fewer letters than this ...
SCAN_MIN_COVER = 0.4       # ... and pictures over this share of its area counts as a scan


def _image_cover(page) -> float:
    w, h = page.get_size()
    area = 0.0
    for o in page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE], max_depth=5):
        l, b, r, t = o.get_bounds()
        area += max(0, min(r, w) - max(l, 0)) * max(0, min(t, h) - max(b, 0))
    return min(1.0, area / (w * h)) if w and h else 0.0


def read_pdf(data) -> Extraction:
    try:
        doc = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as e:
        reason = "It asks for a password, which is not bypassed" if "password" in str(e).lower() else str(e)
        raise ImportRefused(f"The PDF cannot be opened. {reason}") from None
    b, problems = TextBuilder(), []
    try:
        for i in range(len(doc)):
            page = doc[i]
            label = doc.get_page_label(i) or str(i + 1)
            tp = page.get_textpage()
            text = tp.get_text_range().replace("\r\n", "\n").replace("\ufffe", "\u00ad").rstrip("\n")
            tp.close()
            if i:
                b.add("\n")
            start = b.pos
            b.add(text)
            b.mark("page", start, label=label, value={"index": i + 1})
            if len(text.strip()) < SCAN_MAX_CHARS:
                if _image_cover(page) >= SCAN_MIN_COVER:
                    problems.append(Problem("scanned-page", "The page is a picture. Its text needs recognition, a separate step", start=start, end=start, page=label))
                elif not text.strip():
                    problems.append(Problem("empty-page", "The page has no text", "info", start=start, end=start, page=label))
            page.close()
        hints = {k: v for k, name in (("title", "Title"), ("author", "Author")) if (v := doc.get_metadata_dict().get(name, "").strip())}
    finally:
        doc.close()
    return Extraction("pdf", "application/pdf", b.layers(problems), problems, hints, {"library": "pypdfium2"})
