"""EPUB: the chapters in reading order."""
import posixpath
from urllib.parse import unquote

from lxml import etree, html

from ..problems import Problem
from .archive import Archive
from .markup import local, parse_xml, walk_html
from .model import Extraction, ImportRefused, TextBuilder


def read_epub(data, max_bytes) -> Extraction:
    a = Archive(data, max_bytes)
    if "META-INF/rights.xml" in a.names:
        raise ImportRefused("This book has copy protection. It is not removed")
    encrypted = set()
    if raw := a.read("META-INF/encryption.xml"):
        encrypted = {unquote(e.get("URI") or "") for e in parse_xml(raw).iter() if local(e) == "CipherReference"}
    container = a.read("META-INF/container.xml")
    rootfile = next((e.get("full-path") for e in parse_xml(container).iter() if local(e) == "rootfile"), None) if container else None
    opf = a.read(rootfile) if rootfile else None
    if not opf:
        raise ImportRefused("This container is not an EPUB book")
    package = parse_xml(opf)
    items = {e.get("id"): e.get("href") for e in package.iter() if local(e) == "item"}
    names = {"title": "title", "creator": "author", "language": "language", "publisher": "publisher", "rights": "license"}
    hints = {}
    for e in package.iter():
        if (n := local(e)) in names and (e.text or "").strip():
            hints.setdefault(names[n], e.text.strip())
    b, problems = TextBuilder(), []
    for ref in (e.get("idref") for e in package.iter() if local(e) == "itemref"):
        name = posixpath.normpath(posixpath.join(posixpath.dirname(rootfile), unquote(items.get(ref) or "")))
        if name in encrypted:
            raise ImportRefused("The text of this book is protected by encryption. It is not removed")
        raw = a.read(name)
        if raw is None:
            problems.append(Problem("chapter-missing", f"The book lists a chapter that is not there: {name}"))
            continue
        try:
            root = parse_xml(raw)
        except ImportRefused:
            root = html.document_fromstring(raw)
            problems.append(Problem("chapter-repaired", f"Damaged markup was read leniently: {name}"))
        body = next((e for e in root.iter() if local(e) == "body"), None)
        if body is None:
            continue
        chapter = TextBuilder()
        walk_html(body, chapter)
        if not chapter.pos:
            continue
        b.new_line()
        start = b.pos
        for s, e, f in chapter.fonts:
            b.add(chapter.text[s:e], f)
        for m in chapter.marks:
            b.mark(m.kind, start + m.start, start + m.end, m.label, m.value)
        b.mark("chapter", start, label=name)
    return Extraction("epub", "application/epub+zip", b.layers(problems), problems, hints)
