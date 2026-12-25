"""XML: TEI and EpiDoc with editorial marks, ALTO from OCR, and any other XML by element.

Rules for TEI. The diplomatic layer shows what stands in the witness. The corrected layer shows the text as the editor reads it.

  element                       diplomatic          corrected
  orig, sic, del, surplus, am   text                left out
  ex, supplied, corr, reg       left out            text
  abbr, unclear, add, w, name   text                text
  gap, note, rdg                nothing, a mark     nothing, a mark
"""
import re
from collections import Counter

from ..problems import Problem
from .markup import entity_problems, local, parse_xml
from .model import Alignment, Extraction, ImportRefused, Layer, TextBuilder

TEI = "http://www.tei-c.org/ns/1.0"
ONLY_DIPLOMATIC = {"orig", "sic", "del", "am", "surplus"}
ONLY_CORRECTED = {"ex", "supplied", "corr", "reg"}
BLOCK = {"div": "division", "p": "paragraph", "ab": "paragraph", "lg": "stanza", "l": "verse_line", "head": "heading", "sp": "speech", "speaker": "speaker",
         "item": "item", "list": None, "opener": None, "closer": None, "trailer": None, "stage": "stage", "quote": None, "u": "utterance", "front": None, "back": None, "row": None}
MARKED = {"unclear", "supplied", "ex", "del", "add", "sic", "corr", "orig", "reg", "surplus", "abbr", "hi", "foreign", "quote", "persName", "placeName", "name", "date", "num", "seg", "said"}
PLAIN = {"body", "text", "TEI", "w", "pc", "expan", "choice", "app", "lem", "roleName", "subst", "s", "phr", "cl", "c", "rs", "geogName", "orgName", "title", "ref", "q", "emph", "term", "group", "cell", "table",
         "forename", "surname", "addName", "genName", "measure", "handShift", "g", "bibl"}
POINTS = {"gap", "note", "rdg", "space", "pb", "cb", "lb", "milestone", "figure"}
BORDERS = {"witStart": False, "lacunaEnd": False, "witEnd": True, "lacunaStart": True}
NOT_TEXT = {"translation", "commentary", "bibliography", "apparatus", "textpart_commentary"}


def _attrs(el):
    return {re.sub(r"^\{[^}]*\}", "", k): v for k, v in el.attrib.items()} or None


def _signs(wit) -> set[str]:
    return {w.lstrip("#") for w in (wit or "").split()}


def _flat(el):
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


class _Walk:
    """One pass that writes both layers, so that their alignment is known and not guessed."""

    def __init__(self, witness=None, absent=False):
        self.witness, self.absent = witness, absent             # the one witness to read out of an apparatus; absent: its text has not begun or has a gap
        self.unnamed = self.empty = 0                          # places where the apparatus does not name the witness, or has no lemma to read
        self.d, self.c = TextBuilder(), TextBuilder()
        self.pending = {id(self.d): False, id(self.c): False}
        self.space: dict[int, int | None] = dict.fromkeys(self.pending)      # where a space was written in one layer only
        self.anchors: list[tuple[int, int, int, int]] = []     # corrected start, end, diplomatic start, end: the same characters
        self.unknown: Counter = Counter()

    def put(self, s, targets):
        if self.absent:
            return
        for part in re.findall(r"\s+|\S+", s or ""):
            if part.isspace():
                for b in targets:
                    self.pending[id(b)] = True
                continue
            self.flush_space(targets)
            starts = [b.pos for b in targets]
            for b in targets:
                b.add(part)
            if len(targets) == 2:
                self.anchors.append((starts[1], self.c.pos, starts[0], self.d.pos))

    def flush_space(self, targets):
        """Write a waiting space. The same space may enter the two layers at different moments, around text that only one of them has."""
        for b in targets:
            key = id(b)
            if self.pending[key] and b.parts and not b.ends_with("\n"):
                self.space[key] = b.pos
                b.add(" ")
            self.pending[key] = False
        d, c = self.space[id(self.d)], self.space[id(self.c)]
        if d is not None and c is not None:
            self.anchors.append((c, c + 1, d, d + 1))
            self.space = dict.fromkeys(self.space)
        elif len(targets) == 2:
            self.space = dict.fromkeys(self.space)

    def line(self, targets):
        added = []
        for b in targets:
            self.pending[id(b)] = False
            if b.parts and not b.ends_with("\n"):
                b.add("\n")
                added.append(b)
        if len(added) == 2:
            self.anchors.append((self.c.pos - 1, self.c.pos, self.d.pos - 1, self.d.pos))

    def go(self, el, targets):
        tag = local(el)
        if tag is None:
            return
        if tag in ONLY_DIPLOMATIC:
            targets = [b for b in targets if b is self.d]
        elif tag in ONLY_CORRECTED:
            targets = [b for b in targets if b is self.c]
        if tag in BORDERS:
            if self.witness in _signs(el.get("wit") or el.getparent().get("wit")):
                self.absent = BORDERS[tag]
            return
        if tag == "app":
            readings = [x for x in el.iter() if local(x) in ("lem", "rdg")]
            if self.witness:
                self.apparatus(readings, targets)
                return
            self.empty += not any(local(x) == "lem" for x in readings) and not any(local(y) in BORDERS for y in el.iter())
        rest = {k: v for k, v in (_attrs(el) or {}).items() if k != "n"}
        if self.absent and (tag in POINTS or tag not in BLOCK):
            for child in el if tag not in POINTS else ():
                self.go(child, targets)                        # the text of the witness may begin again inside
                self.put(child.tail, targets)
            return
        if tag in POINTS:
            if tag in ("note", "rdg"):
                rest["text"] = _flat(el)
            if tag == "lb":
                self.line(targets)
            kind = {"rdg": "reading", "pb": "page", "cb": "column", "lb": "line_break"}.get(tag, tag)
            for b in targets:
                b.mark(kind, b.pos, label=el.get("n"), value=dict(rest) or None)
            return
        if not targets:
            return
        block = tag in BLOCK
        kind = BLOCK.get(tag) if block else tag if tag in MARKED else None
        if not block and tag not in MARKED and tag not in PLAIN:
            self.unknown[tag] += 1
        if block:
            self.line(targets)
        elif kind and (el.text or "")[:1].strip():
            self.flush_space(targets)
        starts = [b.pos for b in targets]
        self.put(el.text, targets)
        for child in el:
            self.go(child, targets)
            self.put(child.tail, targets)
        for b, start in zip(targets, starts):
            if kind and b.pos > start:
                b.mark(kind, start, label=el.get("n"), value=dict(rest) or None)
        if block:
            self.line(targets)

    def apparatus(self, readings, targets):
        """Only the reading of the chosen witness. If it is not named, it goes with the lemma, as printed editions have it."""
        mine = [x for x in readings if self.witness in _signs(x.get("wit"))]
        if not mine and not self.absent and (mine := [x for x in readings if local(x) == "lem" and not x.get("wit")]):
            self.unnamed += 1
        for x in mine:
            self.put(x.text, targets)
            for child in x:
                self.go(child, targets)
                self.put(child.tail, targets)

    def finish(self) -> tuple[str, str]:
        texts = []
        for b in (self.d, self.c):
            text = b.text.rstrip("\n ")
            for m in b.marks:
                m.start, m.end = min(m.start, len(text)), min(m.end, len(text))
                while m.end > m.start and text[m.end - 1] in "\n ":
                    m.end -= 1
            texts.append(text)
        return texts[0], texts[1]

    def alignment(self, dtext, ctext) -> list[Alignment]:
        out: list[Alignment] = []

        def push(a, b, p, q, rule):
            if a == b and p == q:
                return
            if out and out[-1].rule == rule == "copy" and out[-1].end == a and out[-1].parent_end == p:
                out[-1].end, out[-1].parent_end = b, q
            else:
                out.append(Alignment(a, b, p, q, rule))

        ci = di = 0
        for a, b, p, q in [*self.anchors, (len(ctext), len(ctext), len(dtext), len(dtext))]:
            # The end of one layer may have been trimmed. The shared part is then shorter by the same number of characters in both.
            shared = max(0, min(b, len(ctext)) - a) if len(ctext) - a < len(dtext) - p else max(0, min(q, len(dtext)) - p)
            a, p = min(a, len(ctext)), min(p, len(dtext))
            b, q = a + shared, p + shared
            push(ci, a, di, p, "editor" if di == p else "editor-omit" if ci == a else "editor-replace")
            push(a, b, p, q, "copy")
            ci, di = b, q
        return out


def _hints(root) -> dict[str, str]:
    ns = {"t": TEI}
    h = root.find("t:teiHeader", ns)
    if h is None:
        return {}
    def get(path):
        e = h.find(path, ns)
        return _flat(e) if e is not None else ""
    out = {"title": get(".//t:titleStmt/t:title"), "author": get(".//t:titleStmt/t:author"), "editor": get(".//t:titleStmt/t:editor"),
           "publisher": get(".//t:publicationStmt/t:publisher") or get(".//t:publicationStmt/t:authority"), "geographic_origin": get(".//t:origPlace"),
           "archive": get(".//t:msIdentifier/t:repository"), "shelfmark": get(".//t:msIdentifier/t:idno")}
    lic = h.find(".//t:licence", ns)
    if lic is not None:
        out["license"] = " ".join(x for x in (lic.get("target"), _flat(lic)) if x)
    date = h.find(".//t:origDate", ns)
    if date is not None:
        a, z = (date.get(k) for k in ("notBefore", "notAfter"))
        span = f"({a or '?'} to {z or '?'})" if a or z else f"({date.get('when')})" if date.get("when") else ""
        out["composition_date"] = " ".join(x for x in (_flat(date), span) if x)
    return {k: v for k, v in out.items() if v}


def witnesses(root) -> list[str]:
    """Signs of the witnesses, as listed in the header or used in the apparatus."""
    listed = [i for e in root.iter(f"{{{TEI}}}witness") if (i := e.get("{http://www.w3.org/XML/1998/namespace}id") or e.get("n"))]
    return listed or sorted({w for e in root.iter(f"{{{TEI}}}lem", f"{{{TEI}}}rdg") for w in _signs(e.get("wit"))})


def read_tei(root, witness=None) -> Extraction:
    ns = {"t": TEI}
    signs = witnesses(root)
    if witness is not None and witness not in signs:
        raise ImportRefused(f"There is no witness '{witness}'. " + (f"Witnesses in this file: {', '.join(signs)}" if signs else "This file has no apparatus"))
    problems = entity_problems(root)
    bodies = root.findall(".//t:text/t:body", ns)
    if not bodies:
        raise ImportRefused("The TEI file has no text body")
    editions = [d for b in bodies for d in b.iterfind(".//t:div[@type='edition']", ns)]
    left_out = sorted({d.get("type") for b in bodies for d in b.iterfind("t:div", ns) if d.get("type") in NOT_TEXT}) if editions else []
    if left_out:
        problems.append(Problem("tei-part-not-imported", f"Parts that are not the text were left in the source file: {', '.join(left_out)}", "info"))
    starts = [_signs(e.get("wit") or e.getparent().get("wit")) for e in root.iter(f"{{{TEI}}}witStart")]
    w = _Walk(witness, any(witness in s for s in starts))
    for el in editions or bodies:
        w.go(el, [w.d, w.c])
    dtext, ctext = w.finish()
    if w.unknown:
        problems.append(Problem("tei-element-not-interpreted", "Elements read as plain text: " + ", ".join(f"{k} ({n})" for k, n in sorted(w.unknown.items())), count=sum(w.unknown.values())))
    if w.unnamed:
        problems.append(Problem("tei-witness-silent", f"The apparatus does not name {witness} at these places. It was read as agreeing with the lemma", count=w.unnamed))
    if w.empty:
        problems.append(Problem("tei-apparatus-without-text", f"Places of variation without a lemma are missing in this text. Import one witness: {', '.join(signs)}", count=w.empty))
    layers = [Layer("diplomatic", "default", dtext, w.d.marks)]
    if ctext != dtext:
        layers.append(Layer("corrected", "editor", ctext, w.c.marks, "default", w.alignment(dtext, ctext)))
    return Extraction("tei", "application/tei+xml", layers, problems, {**_hints(root), **({"witnesses": ", ".join(signs)} if signs else {})},
                      {"rules": "tei-2", **({"section": f"witness {witness}", "section_place": [signs.index(witness), signs.index(witness)]} if witness else {})})


def read_alto(root) -> Extraction:
    b = TextBuilder()
    for page in (e for e in root.iter() if local(e) == "Page"):
        b.new_line()
        p0 = b.pos
        for line in (e for e in page.iter() if local(e) == "TextLine"):
            b.new_line()
            l0 = b.pos
            for el in line:
                if local(el) == "SP":
                    b.add(" ")
                elif local(el) in ("String", "HYP"):
                    s = b.pos
                    b.add(el.get("CONTENT") or "")
                    if el.get("WC"):
                        b.mark("ocr_word", s, value={"confidence": float(el.get("WC"))})
            b.mark("line", l0)
        b.mark("page", p0, label=page.get("PHYSICAL_IMG_NR") or page.get("ID"))
    problems = [Problem("ocr-output", "This text was made by recognition software and was not checked by a person")]
    return Extraction("alto", "application/alto+xml", b.layers(problems), problems)


def read_xml(data, witness=None) -> Extraction:
    root = parse_xml(data)
    if root.tag in (f"{{{TEI}}}TEI", f"{{{TEI}}}teiCorpus"):
        return read_tei(root, witness)
    if witness is not None:
        raise ImportRefused("Only a TEI file has witnesses to choose from")
    if local(root) == "alto":
        return read_alto(root)
    b, tree = TextBuilder(), root.getroottree()

    def piece(s, el):
        s = re.sub(r"\s+", " ", s or "").strip()
        if s:
            b.new_line()
            start = b.pos
            b.add(s)
            b.mark("element", start, label=tree.getpath(el), value=_attrs(el))

    def go(el):
        piece(el.text, el)
        for child in el:
            if local(child) is not None:
                go(child)
            piece(child.tail, el)

    go(root)
    problems = entity_problems(root) + [Problem("generic-xml", "Unknown kind of XML: the text was read element by element, without its meaning")]
    return Extraction("xml", "application/xml", b.layers(problems), problems)
