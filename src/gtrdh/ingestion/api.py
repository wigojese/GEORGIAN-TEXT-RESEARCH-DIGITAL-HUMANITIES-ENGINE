"""Choose a reader by the content of the file, then check the result."""
from pathlib import Path

from .. import text as text_checks
from ..problems import Problem
from . import conllu, docx, epub, markup, pdf, plain, tei
from .model import Extraction, ImportRefused

DEFAULT_MAX_BYTES = 200_000_000
IMAGES = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"II*\x00": "image/tiff", b"MM\x00*": "image/tiff",
          b"\x00\x00\x00\x0cjP  ": "image/jp2"}
SUFFIXES = {".txt": "text", ".md": "markdown", ".markdown": "markdown", ".html": "html", ".htm": "html", ".xhtml": "html", ".csv": "csv", ".tsv": "csv",
            ".json": "json", ".jsonl": "json", ".xml": "xml", ".tei": "xml", ".conllu": "conllu", ".docx": "docx", ".doc": "doc", ".pdf": "pdf", ".epub": "epub",
            ".png": "image", ".jpg": "image", ".jpeg": "image", ".tif": "image", ".tiff": "image", ".jp2": "image", ".webp": "image"}


def _content_kind(data: bytes) -> str | None:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "doc"
    if data.startswith(b"PK\x03\x04"):
        return "zip"
    if any(data.startswith(m) for m in IMAGES) or (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        return "image"
    return None


def extract(path, *, encoding: str | None = None, text_field: str | None = None, legacy: bool = False, section: str | None = None, max_bytes: int = DEFAULT_MAX_BYTES) -> Extraction:
    """Read a file into text layers, marks, problems and metadata hints.

    encoding    for text files that are not UTF-8; it is never guessed
    text_field  the column (CSV) or key (JSON) that holds the text
    legacy      the user confirms that a text file is Georgian in the AcadNusx encoding
    section     the heading, or its number as #3, of the one part to read from a Markdown collection; or the sign of one witness in the apparatus of a TEI file
    """
    path = Path(path)
    if path.stat().st_size > max_bytes:
        raise ImportRefused(f"The file is larger than the limit of {max_bytes} bytes")
    data = path.read_bytes()
    if not data:
        raise ImportRefused("The file is empty")
    kind = SUFFIXES.get(path.suffix.lower())
    if kind is None:
        raise ImportRefused(f"No reader for '{path.suffix}' files. Known: {', '.join(sorted(SUFFIXES))}")
    found = _content_kind(data)
    if (found or kind in ("pdf", "doc", "docx", "epub", "image")) and found != ("zip" if kind in ("docx", "epub") else kind):
        raise ImportRefused(f"The name says {path.suffix}, the content is {found or 'something else'}. Rename the file if the content is right")

    if section is not None and kind not in ("markdown", "xml"):
        raise ImportRefused("Only Markdown and TEI files have parts to choose from")
    if kind == "text":
        x = plain.read_text(data, encoding, legacy)
    elif kind == "markdown":
        x = plain.read_markdown(data, encoding, section)
    elif kind == "csv":
        x = plain.read_csv(data, encoding, text_field, "\t" if path.suffix.lower() == ".tsv" else ",")
    elif kind == "json":
        x = plain.read_json(data, encoding, text_field, path.suffix.lower() == ".jsonl")
    elif kind == "html":
        x = markup.read_html(data, encoding)
    elif kind == "xml":
        x = tei.read_xml(data, section)
    elif kind == "conllu":
        x = conllu.read_conllu(data)
    elif kind == "docx":
        x = docx.read_docx(data, max_bytes)
    elif kind == "doc":
        x = docx.read_doc(path, max_bytes)
    elif kind == "epub":
        x = epub.read_epub(data, max_bytes)
    elif kind == "pdf":
        x = pdf.read_pdf(data)
    else:
        media = next((t for m, t in IMAGES.items() if data.startswith(m)), "image/webp")
        x = Extraction("image", media, [], [Problem("image-needs-ocr", "An image has no text layer. Recognition is a separate step that does not exist yet", "info")])
    if x.layers:
        if "\x00" in x.main.text:
            raise ImportRefused("The text contains NUL characters, so this is probably not a text file")
        x.problems += text_checks.check(x.main.text)
        if not x.main.text.strip():
            x.problems.append(Problem("no-text", "No text was found in the file"))
    return x
