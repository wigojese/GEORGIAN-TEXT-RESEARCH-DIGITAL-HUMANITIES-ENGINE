"""HTML, and the safe XML parser that all XML readers share."""
import re

from lxml import etree, html

from ..problems import Problem
from .model import Extraction, ImportRefused, TextBuilder

SKIP = {"script", "style", "template", "head", "noscript", "iframe", "object", "svg"}
BLOCK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "ul", "ol", "table", "tr", "blockquote", "pre", "section", "article", "header", "footer",
         "main", "nav", "aside", "dl", "dt", "dd", "figure", "figcaption", "hr", "center", "body", "address", "form"}


def parse_xml(data: bytes) -> etree._Element:
    """No external entities, no DTD, no network, default size limits of the library."""
    try:
        return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False, huge_tree=False))
    except etree.XMLSyntaxError as e:
        raise ImportRefused(f"The XML is damaged: {e}") from None


def entity_problems(root) -> list[Problem]:
    names = [e.name for e in root.iter(etree.Entity)]
    return [Problem("unresolved-entity", f"Entities defined outside the text were not read: {', '.join(sorted(set(names)))}", count=len(names))] if names else []


def local(el) -> str | None:
    return etree.QName(el).localname if isinstance(el.tag, str) else None


def walk_html(root, b: TextBuilder):
    """Text as a browser would break it. Spaces collapse, except inside <pre>."""
    def put(s, font, pre):
        if not s:
            return
        if not pre:
            s = re.sub(r"[ \t\r\n\f]+", " ", s)
            if not b.parts or b.ends_with(" \n\t"):
                s = s.lstrip(" ")
        b.add(s, font)

    def trim():
        while b.parts and b.parts[-1].endswith(" "):
            cut = len(b.parts[-1]) - len(b.parts[-1].rstrip(" "))
            b.parts[-1] = b.parts[-1][:-cut]
            b.pos -= cut
            s, e, f = b.fonts.pop()
            if not b.parts[-1]:
                b.parts.pop()
            if e - cut > s:
                b.fonts.append((s, e - cut, f))

    def line():
        trim()
        b.new_line()

    def go(el, font, pre):
        tag = local(el)
        if tag is None or tag in SKIP:
            return
        block = tag in BLOCK
        font = el.get("face") or font if tag == "font" else font
        if m := re.search(r"font-family\s*:\s*['\"]?([^;,'\"]+)", el.get("style") or ""):
            font = m[1]
        pre = pre or tag == "pre"
        if block:
            line()
        start = b.pos
        put(el.text, font, pre)
        for i, child in enumerate(el):
            name = local(child)
            if name == "br":
                trim()
                b.add("\n", font)
            elif name in ("td", "th") and i and b.parts and not b.ends_with("\n"):
                trim()
                b.add("\t", font)
            go(child, font, pre)
            put(child.tail, font, pre)
        if block:
            trim()
            if b.pos > start:
                if tag == "p" or tag == "li" or tag == "blockquote":
                    b.mark("paragraph", start)
                elif re.fullmatch("h[1-6]", tag):
                    b.mark("heading", start, label=tag[1])
            line()

    go(root, None, False)
    while b.parts and b.ends_with("\n "):
        b.parts[-1] = b.parts[-1][:-1]
        b.pos -= 1
        s, e, f = b.fonts.pop()
        if e - 1 > s:
            b.fonts.append((s, e - 1, f))
        if not b.parts[-1]:
            b.parts.pop()
    for m in b.marks:
        m.end = min(m.end, b.pos)


def read_html(data, encoding) -> Extraction:
    problems: list[Problem] = []
    declared = re.search(rb"charset\s*=\s*[\"']?([A-Za-z0-9_\-]+)", data[:4096])
    from .plain import decode_bytes
    text, enc = decode_bytes(data, encoding or (declared[1].decode("ascii") if declared and not data.startswith((b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")) else None), problems)
    try:
        root = html.document_fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", text))
    except (etree.ParserError, ValueError) as e:
        raise ImportRefused(f"No HTML document found: {e}") from None
    b = TextBuilder()
    body = root.find("body")
    if body is None:
        if root.findall(".//frame"):
            raise ImportRefused("This page only holds frames. Import the pages it points to")
        raise ImportRefused("The page has no body")
    walk_html(body, b)
    title = (root.findtext(".//title") or "").strip()
    return Extraction("html", "text/html", b.layers(problems), problems, {"title": title} if title else {}, {"encoding": enc})
