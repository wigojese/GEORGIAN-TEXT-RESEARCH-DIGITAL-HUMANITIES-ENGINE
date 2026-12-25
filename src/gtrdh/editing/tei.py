"""Write TEI P5: a stored text with its marks, or several witnesses with an apparatus.

What the reader in ingestion/tei.py takes from a file, this module can write again. White space is not kept letter by letter; lines are.
"""
import re
from bisect import bisect_left

from lxml import etree

from .. import __version__
from ..ingestion.model import Mark

TEI, XML = "http://www.tei-c.org/ns/1.0", "http://www.w3.org/XML/1998/namespace"
ONLY_SOURCE, ONLY_SECOND = {"orig", "sic", "del", "am", "surplus"}, {"ex", "supplied", "corr", "reg"}
LEAF = {"paragraph": "p", "verse_line": "l", "heading": "head", "speaker": "speaker", "stage": "stage", "item": "item", "utterance": "u"}
HOLDER = {"division": "div", "stanza": "lg", "speech": "sp"}
POINT = {"gap": "gap", "note": "note", "space": "space", "page": "pb", "column": "cb", "line_break": "lb", "milestone": "milestone", "figure": "figure", "reading": "rdg"}
INLINE = {"unclear", "supplied", "ex", "del", "add", "sic", "corr", "orig", "reg", "surplus", "abbr", "hi", "foreign", "quote", "persName", "placeName", "name", "date", "num", "seg", "said"}
SURE = {"certain": "high", "probable": "medium", "possible": "low", "disputed": "low", "unknown": "unknown"}


def _el(tag, parent=None, text=None, **attrs):
    e = etree.Element(f"{{{TEI}}}{tag}", nsmap={None: TEI}) if parent is None else etree.SubElement(parent, f"{{{TEI}}}{tag}")
    for k, v in attrs.items():
        if v not in (None, ""):
            e.set({"xmlid": f"{{{XML}}}id", "xmllang": f"{{{XML}}}lang"}.get(k, k), str(v))
    e.text = text
    return e


def _given(m: Mark) -> dict:
    """Attributes as they stood in the source file."""
    out = {k: v for k, v in (m.value or {}).items() if k != "text"}
    out = {{"id": f"{{{XML}}}id", "lang": f"{{{XML}}}lang", "space": f"{{{XML}}}space"}.get(k, k): str(v) for k, v in out.items()}
    return {"n": m.label, **out} if m.label else out


# ---------- header ----------

def _header(root, meta, how: list[str], witnesses=None):
    """Every statement keeps its source. Disputed statements stand side by side."""
    said: dict[str, list] = {}
    for s in meta["statements"]:
        if s.get("value") not in (None, ""):
            said.setdefault(s["field"], []).append(s)
    first = lambda f: str(said[f][0]["value"]) if f in said else None
    h = _el("teiHeader", root)
    f = _el("fileDesc", h)
    t = _el("titleStmt", f)
    _el("title", t, meta["title"])
    for s in said.get("author", []) + said.get("attributed_author", []):
        _el("author", t, str(s["value"]), cert=SURE.get("possible" if s["field"] == "attributed_author" else s.get("certainty")))
    for s in said.get("editor", []):
        _el("editor", t, str(s["value"]))
    p = _el("publicationStmt", f)
    _el("publisher", p, "Written by gtrdh " + __version__ + ". This file is not a publication")
    a = _el("availability", p, status="restricted")
    rights = meta.get("rights") or {}
    _el("p", a, "; ".join(x for x in (rights.get("licence"), rights.get("rights_holder"), f"basis: {rights['basis']}" if rights.get("basis") else None) if x) or "Rights not stated")
    if said:
        n = _el("notesStmt", f)
        for field, rows in said.items():
            for s in rows:
                span = f" [{s.get('from') if s.get('from') is not None else '?'} to {s.get('to') if s.get('to') is not None else '?'}]" if s.get("from") is not None or s.get("to") is not None else ""
                _el("note", n, f"{field}: {s['value']}{span} (source: {s.get('source') or 'not given'})", type="metadata", cert=SURE.get(s.get("certainty")))
    d = _el("sourceDesc", f)
    if witnesses:
        lw = _el("listWit", d)
        for sign, w in witnesses.items():
            e = _el("witness", lw, w["title"], xmlid=sign)
            if w.get("kind") or w.get("shelfmark") or w.get("holder"):
                e.text += " (" + ", ".join(str(x) for x in (w.get("kind"), w.get("holder"), w.get("shelfmark")) if x) + ")"
    elif {"archive", "shelfmark", "manuscript_date", "geographic_origin"} & set(said) or meta.get("parts"):
        ms = _el("msDesc", d)
        i = _el("msIdentifier", ms)
        if "archive" in said:
            _el("repository", i, first("archive"))
        _el("idno", i, first("shelfmark") or "unknown")
        if {"manuscript_date", "geographic_origin"} & set(said):
            o = _el("origin", _el("history", ms))
            for s in said.get("manuscript_date", []):
                year = lambda y: None if y is None else f"{y:04d}" if y >= 0 else f"-{-y:04d}"
                _el("origDate", o, str(s["value"]), notBefore=year(s.get("from")), notAfter=year(s.get("to")), cert=SURE.get(s.get("certainty")))
            for s in said.get("geographic_origin", []):
                _el("origPlace", o, str(s["value"]))
        for x in meta.get("parts") or []:
            part = _el("msPart", ms, type=x["kind"])
            _el("idno", _el("msIdentifier", part), x["locus"])
            _el("p", part, "; ".join(y for y in (x["kind"].replace("_", " "), x.get("hand") and f"hand {x['hand']}", x.get("note")) if y))
    else:
        _el("bibl", d, first("edition") or "Edition not stated")
    e = _el("editorialDecl", _el("encodingDesc", h))
    for line in how:
        _el("p", e, line)
    if meta.get("people"):
        lp = _el("listPerson", _el("particDesc", _el("profileDesc", h)))
        for i, name, note in meta["people"]:
            q = _el("person", lp, xmlid=i)
            _el("persName", q, name)
            if note:
                _el("note", q, note)


def _finish(root) -> bytes:
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8")


# ---------- one text with one or two layers ----------

def _merge(text, second, name):
    """One row of characters for both layers: (joint text, position map of each layer, stretches that stand in one layer only)."""
    if second is None:
        return text, list(range(len(text) + 1)), None, []
    other, _, alignment = second
    out, at, d, c, only = [], 0, [0] * (len(text) + 1), [0] * (len(other) + 1), []

    def put(piece, dpos=None, cpos=None, tag=None):
        nonlocal at
        if tag and piece:
            only.append((at, at + len(piece), tag))
        for i in range(len(piece)):
            if dpos is not None:
                d[dpos + i] = at + i
            if cpos is not None:
                c[cpos + i] = at + i
        out.append(piece)
        at += len(piece)
    words = name == "normalized"
    rows = [[a.start, a.end, a.parent_start, a.parent_end, a.rule] for a in alignment]
    if words:                                          # a change of spelling is shown on the whole word
        wide = []
        for s, e, ps, pe, rule in rows:
            if rule == "copy":
                wide.append([s, e, ps, pe, rule])
                continue
            if wide and wide[-1][4] == "copy" and wide[-1][1] == s:
                k = len(re.search(r"\w*$", other[wide[-1][0]:wide[-1][1]])[0])
                s, ps = s - k, ps - k
                wide[-1][1], wide[-1][3] = s, ps
            elif wide and wide[-1][1] == s:
                s, ps = wide[-1][0], wide[-1][2]
                wide.pop()
            wide.append([s, e, ps, pe, rule])
        rows, grown = [], None
        for r in wide:
            if grown is not None and r[4] == "copy":
                k = len(re.match(r"\w*", other[r[0]:r[1]])[0])
                grown[1], grown[3], r[0], r[2] = grown[1] + k, grown[3] + k, r[0] + k, r[2] + k
                if r[0] < r[1]:
                    grown = None
            if r[4] != "copy":
                if grown is not None and grown[1] > r[0]:
                    r[0], r[2] = grown[1], grown[3]
                if grown is not None and grown[1] == r[0]:
                    grown[1], grown[3] = max(grown[1], r[1]), max(grown[3], r[3])
                    continue
                grown = r
            rows.append(r)
    dn = cn = 0
    for s, e, ps, pe, rule in rows + [[len(other), len(other), len(text), len(text), "copy"]]:
        put(text[dn:ps], dn, None, "orig" if words else "surplus")
        put(other[cn:s], None, cn, "reg" if words else "supplied")
        if rule == "copy" and text[ps:pe] == other[s:e]:
            put(text[ps:pe], ps, s)
        else:
            put(text[ps:pe], ps, None, "orig" if words else "surplus")
            put(other[s:e], None, s, "reg" if words else "supplied")
        dn, cn = pe, e
    d[len(text)] = c[len(other)] = at
    for m in (d, c):                                   # positions that belong to no character of this layer keep the order
        for i in range(len(m) - 2, -1, -1):
            m[i] = min(m[i], m[i + 1])
    return "".join(out), d, c, only


class _Inline:
    """Writes one stretch of text with marks into an element. Marks that cross are cut and joined by next and prev."""

    def __init__(self):
        self.pieces = 0

    def write(self, parent, text, s, e, marks, points, breaks):
        """marks: (start, end, tag, attributes), already cut to s and e. points: position -> list of functions that add an empty element."""
        self.stack, self.text, self.at = [(parent, e, None)], text, s
        opening = sorted((m for m in marks if m[0] < m[1]), key=lambda m: (m[0], -m[1]))
        i, last = 0, s
        cuts = sorted({s, e, *(m[0] for m in opening), *(m[1] for m in opening), *points, *(x for b in breaks for x in (b, b + 1))})
        cuts = [c for c in cuts if s <= c <= e]
        for k, c in enumerate(cuts):
            self._close(c)
            for add in points.get(c, ()):
                add(self.stack[-1][0])
            while i < len(opening) and opening[i][0] == c:
                self._open(*opening[i][1:], c)
                i += 1
            stop = cuts[k + 1] if k + 1 < len(cuts) else e
            if c in breaks:
                if not any(a == "lb" for a in breaks[c]):
                    _el("lb", self.stack[-1][0])
                continue
            self._say(text[c:stop])
            last = stop
        return last

    def _say(self, s):
        e = self.stack[-1][0]
        if len(e):
            e[-1].tail = (e[-1].tail or "") + s
        else:
            e.text = (e.text or "") + s

    def _open(self, end, tag, attrs, at):
        e = _el(tag, self.stack[-1][0])
        for k, v in attrs.items():
            e.set(k, v)
        self.stack.append((e, end, (tag, attrs)))
        for j in range(len(self.stack) - 1, 1, -1):    # a mark that ends later than the one around it must be cut there
            if self.stack[j][1] > self.stack[j - 1][1]:
                self.stack[j] = (*self.stack[j][:2], self.stack[j][2])

    def _close(self, c):
        """Close what ends here; what is open inside of it goes on in a new piece."""
        lowest = next((j for j in range(1, len(self.stack)) if self.stack[j][1] <= c), None)
        if lowest is None:
            return
        again = [x for x in self.stack[lowest:] if x[1] > c]
        del self.stack[lowest:]
        for old, end, (tag, attrs) in again:
            attrs = {k: v for k, v in attrs.items() if not k.startswith("{")}
            e = _el(tag, self.stack[-1][0])
            for k, v in attrs.items():
                e.set(k, v)
            for x in (old, e):
                if x.get(f"{{{XML}}}id") is None:
                    self.pieces += 1
                    x.set(f"{{{XML}}}id", f"piece{self.pieces}")
            old.set("next", "#" + e.get(f"{{{XML}}}id"))
            e.set("prev", "#" + old.get(f"{{{XML}}}id"))
            self.stack.append((e, end, (tag, attrs)))


def _pair(root):
    """sic beside corr, and orig beside reg, form a choice."""
    for one, two in (("sic", "corr"), ("orig", "reg")):
        for a in list(root.iter(f"{{{TEI}}}{one}")):
            b = a.getnext()
            if b is not None and b.tag == f"{{{TEI}}}{two}" and not a.tail and a.getparent().tag != f"{{{TEI}}}choice":
                parent, tail = a.getparent(), b.tail
                box = etree.Element(f"{{{TEI}}}choice")
                parent.replace(a, box)
                b.tail = None
                box.append(a)
                box.append(b)
                box.tail = tail


def document(meta: dict, text: str, marks: list[Mark], second=None, *, layer="corrected", from_tei=False) -> bytes:
    """second: (text, marks, alignment) of a corrected or normalized layer. meta: title, statements, rights, people, parts."""
    joint, d, c, only = _merge(text, second, layer)
    root = _el("TEI")
    how = ["Lines and paragraphs follow the stored text. White space was not kept letter by letter."]
    if second:
        how.append("The text of the source and the normalized text stand side by side: orig and reg." if layer == "normalized" else "Marked parts tell the witness from the work of the editor.")
    _header(root, meta, how)
    every = [(d[m.start], max(d[m.start], d[m.end - 1] + 1) if m.end > m.start else d[m.start], m) for m in marks]
    if second and layer != "normalized":
        met: dict[str, int] = {}
        for m in second[1]:
            a, b = c[m.start], c[m.end - 1] + 1 if m.end > m.start else c[m.start]
            if m.kind in LEAF or m.kind in HOLDER:     # blocks stand in the same order in both layers; one may reach further
                n = met[m.kind] = met.get(m.kind, 0) + 1
                k = next((i for i, x in enumerate(every) if x[2].kind == m.kind and (n := n - 1) == 0), None)
            elif m.kind in INLINE and m.kind not in ONLY_SECOND:
                k = next((i for i, x in enumerate(every) if (x[2].kind, x[2].label, x[2].value or {}) == (m.kind, m.label, m.value or {}) and x[0] < b and a < x[1]), None)
            else:
                k = None
            if k is not None:
                every[k] = (min(every[k][0], a), max(every[k][1], b), every[k][2])
            elif m.kind not in POINT:                  # points of both layers are the same points
                every.append((a, b, m))
        # A point stands between two characters in each layer. Together they say where it is in the joint row.
        after = lambda at, x: at[x - 1] + 1 if x else 0
        turn: dict[str, list] = {}
        for m in second[1]:
            if m.kind in POINT:
                turn.setdefault(m.kind, []).append(m)
        for i, (a, b, m) in enumerate(every):
            if m.kind in POINT and turn.get(m.kind):
                every[i] = (p := max(after(d, m.start), after(c, turn[m.kind].pop(0).start)), p, m)
    covered = [(a, b) for a, b, m in every if m.kind in ONLY_SOURCE | ONLY_SECOND]
    extra = []
    for a, b, tag in only:                             # what stands in one layer without a mark that says why
        for x, y in sorted(covered) + [(b, b)]:
            piece = joint[a:min(x, b)]
            if piece.strip():
                extra.append((a, min(x, b), tag, {"reason": "undefined"} if tag == "supplied" else {}))
            elif piece and "\n" not in piece:          # a space that only one layer has
                extra.append((a, min(x, b), "orig" if tag in ONLY_SOURCE else "reg", {}))
            a = max(a, y)
    body = _el("body", _el("text", root))
    _Blocks(joint, every, extra, from_tei).write(body)
    _pair(body)
    return _finish(root)


class _Blocks:
    def __init__(self, text, every, extra, from_tei):
        self.text, self.tei, self.inline = text, from_tei, _Inline()
        kinds = lambda table: [(a, b, m) for a, b, m in every if m.kind in table]
        self.inner = [(a, b, m.kind, _given(m) if from_tei or m.kind == "persName" else {}) for a, b, m in every if m.kind in INLINE and a < b] + extra
        self.points: dict[int, list] = {}
        for a, _, m in sorted((x for x in every if x[2].kind in POINT), key=lambda x: x[0]):
            self.points.setdefault(a, []).append(m)
        blocks = kinds(LEAF) + kinds(HOLDER)
        heads = [(a, b, m) for a, b, m in blocks if m.kind == "heading"]
        if not from_tei:                               # in plain files a heading is also counted as a paragraph
            starts = sorted(a for a, *_ in heads)
            blocks = [x for x in blocks if x[2].kind != "paragraph" or (k := bisect_left(starts, x[0])) == len(starts) or starts[k] >= x[1]]
        if heads and not any(m.kind == "division" for *_, m in blocks):
            level = lambda m: int(m.label) if (m.label or "").isdigit() else 1
            for k, (a, _, m) in enumerate(heads):
                end = next((x for x, _, y in heads[k + 1:] if level(y) <= level(m)), len(text))
                blocks.append((a, end, Mark("division", a, end)))
        rank = {"division": 0, "speech": 1, "stanza": 2}
        self.blocks = sorted(blocks, key=lambda x: (x[0], -x[1], rank.get(x[2].kind, 3)))

    def write(self, body):
        self._fill(body, 0, len(self.text), self.blocks)
        if not len(body):
            _el("p", body)

    def _attrs(self, e, m):
        for k, v in (_given(m) if self.tei else {}).items():
            e.set(k, v)

    def _fill(self, parent, s, e, blocks):
        at, k = s, 0
        while k < len(blocks):
            a, b, m = blocks[k]
            a, b = max(a, at), min(b, e)
            inside = []
            k += 1
            while k < len(blocks) and blocks[k][0] < b:
                inside.append(blocks[k])
                k += 1
            if a >= b:
                continue
            self._loose(parent, at, a)
            if m.kind in HOLDER:
                x = _el(HOLDER[m.kind], parent)
                self._attrs(x, m)
                self._fill(x, a, b, inside)
            else:
                holder = parent
                if m.kind == "item":
                    last = parent[-1] if len(parent) else None
                    holder = last if last is not None and last.tag == f"{{{TEI}}}list" else _el("list", parent)
                x = _el(LEAF[m.kind], holder)
                self._attrs(x, m)
                self._line(x, a, b)
            at = b
        self._loose(parent, at, e)

    def _loose(self, parent, s, e):
        """Text outside any named block."""
        for m in re.finditer(r"[^\n]+(?:\n[^\n]+)*", self.text[s:e]):
            if m[0].strip() and not re.fullmatch(r"#{1,6}[ \t]+", m[0]):      # the sign of a Markdown heading is not text
                self._line(_el("p" if parent.tag != f"{{{TEI}}}lg" else "l", parent), s + m.start(), s + m.end())
        between = [p for p in self.points if s <= p < e or s == e == p == len(self.text)]
        for p in sorted(between):                      # a page border between two paragraphs
            for m in self.points.pop(p, []):
                self._point(m, parent)

    def _point(self, m, parent):
        attrs = _given(m) if self.tei else {"n": m.label} if m.label else {}
        tag = POINT[m.kind]
        if tag == "rdg":
            parent = _el("app", parent)
        x = _el(tag, parent, (m.value or {}).get("text"))
        for k, v in attrs.items():
            x.set(k, v)

    def _line(self, x, s, e):
        while e > s and self.text[e - 1] in "\n ":
            e -= 1
        breaks = {p: [] for p in range(s, e) if self.text[p] == "\n"}
        here = {}
        for p in sorted(q for q in self.points if s <= q <= e):
            ms = self.points.pop(p)
            if p - 1 in breaks and any(m.kind == "line_break" for m in ms):
                breaks[p - 1].append("lb")
            here[p] = [lambda parent, m=m: self._point(m, parent) for m in ms]
        cut = [(max(a, s), min(b, e), tag, attrs) for a, b, tag, attrs in self.inner if a < e and b > s]
        self.inline.write(x, self.text, s, e, cut, here, breaks)


# ---------- several witnesses ----------

def apparatus(meta: dict, r: dict, bodies: dict[str, str], places: dict[str, list[tuple]], witnesses: dict[str, dict], *, lead: str, judgements=None) -> bytes:
    """Parallel segmentation. The lead witness gives punctuation, paragraphs and the reading printed as lem; this says nothing about its worth."""
    root = _el("TEI")
    _header(root, meta, ["Variants are encoded by parallel segmentation. Every witness can be read out of this file word by word.",
                         f"Punctuation and paragraphs follow {lead}. The reading in lem is the one of {lead} and not a decision about the original. Differences of punctuation are not recorded.",
                         "The type of a reading describes how it differs from the reading that most witnesses have."], witnesses)
    _el("variantEncoding", root.find(f".//{{{TEI}}}encodingDesc"), method="parallel-segmentation", location="internal")
    cols, names = r["columns"], list(bodies)
    order = [lead, *(n for n in names if n != lead)]
    starts = {e["column"]: e for e in r["entries"]}
    silent = {n: [(g["first"], g["last"]) for g in r["gaps"] if g["witness"] == n] for n in names}
    notes: dict[int, list] = {}
    for n in names:
        a, b = r["coverage"][n]
        if a > 0:
            notes.setdefault(a, []).append((n, "witStart"))
        if b < len(cols):
            notes.setdefault(b, []).append((n, "witEnd"))
        for g, h in silent[n]:
            notes.setdefault(g, []).append((n, "lacunaStart"))
            notes.setdefault(h + 1, []).append((n, "lacunaEnd"))
    body = _el("body", _el("text", root))
    p = _el("p", body)

    def say(s):
        if len(p):
            p[-1].tail = (p[-1].tail or "") + s
        else:
            p.text = (p.text or "") + s

    def before(sign, word):
        """What stands before a word: in the lead witness its own punctuation and paragraph, otherwise a space."""
        nonlocal p
        if isinstance(word, dict):
            word = word[sign]["places"][sign][0]
        if sign != lead:
            say(" ")
            return
        gap = bodies[sign][places[sign][word - 1][1]:places[sign][word][0]] if word else ""
        if "\n" in gap:
            head, _, tail = gap.partition("\n")
            say(re.sub(r"\s+", " ", head))
            p = _el("p", body)
            say(re.sub(r"\s+", " ", tail).lstrip())
        else:
            say(re.sub(r"\s+", " ", gap) or (" " if len(p) or p.text else ""))

    def text_of(sign, a, b):
        return re.sub(r"\s+", " ", bodies[sign][places[sign][a][0]:places[sign][b - 1][1]])
    i = 0
    while i <= len(cols):
        here = notes.get(i, [])
        for n, tag in sorted(here, key=lambda x: x[1] in ("witStart", "lacunaEnd")):
            _el(tag, _el("rdg", _el("app", p), wit=f"#{n}"))
        if i == len(cols):
            break
        if e := starts.get(i):
            said = {n: x for x in e["readings"] for n in x["witnesses"]}
            before(next(n for n in order if n in said and n in said[n]["places"]), said)
            box = _el("app", p, xmlid=f"v{e['entry']}")
            chief = said.get(lead)
            for x in sorted(e["readings"], key=lambda x: x is not chief):
                reading = _el("lem" if x is chief else "rdg", box, wit=" ".join(f"#{n}" for n in x["witnesses"]), type=None if x["class"] == "reference" else x["class"].replace("_", "-"))
                n = next((n for n in order if n in x["places"]), None)
                if n:
                    reading.text = text_of(n, *x["places"][n])
            for j in (judgements or {}).get(e["entry"], []):
                _el("note", box, f"{j['by']}: '{j['reading']}' {j['direction']}" + (f" against '{j['against']}'" if j["against"] is not None else "") + f". {j['reason']}", type="judgement")
            i += e["columns"]
        else:
            n = next(x for x in order if x in cols[i])
            w = cols[i][n]
            before(n, w)
            say(bodies[n][places[n][w][0]:places[n][w][1]])
            i += 1
    return _finish(root)
