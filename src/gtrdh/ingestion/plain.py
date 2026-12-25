"""TXT, Markdown, CSV and JSON."""
import csv
import io
import json
import re

from ..problems import Problem
from .model import Alignment, Extraction, ImportRefused, Layer, Mark, TextBuilder

BOMS = ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe\x00\x00", "utf-32"), (b"\x00\x00\xfe\xff", "utf-32"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))


def decode_bytes(data: bytes, encoding: str | None, problems: list[Problem]) -> tuple[str, str]:
    """UTF-8, or what a byte order mark says, or what the user says. Never a guess."""
    for bom, name in BOMS:
        if data.startswith(bom) and encoding is None:
            problems.append(Problem("byte-order-mark", f"The file starts with a byte order mark ({name}). It is not part of the text", "info"))
            try:
                return data.decode("utf-8-sig" if name == "utf-8" else name), name
            except UnicodeDecodeError as e:
                raise ImportRefused(f"The file claims to be {name}, but byte {e.start} does not fit") from None
    try:
        text = data.decode(encoding or "utf-8")
    except LookupError:
        raise ImportRefused(f"Unknown encoding '{encoding}'") from None
    except UnicodeDecodeError as e:
        raise ImportRefused(f"Byte {e.start} is not valid {encoding or 'UTF-8'}. Name the encoding of the file; it is not guessed") from None
    if "\x00" in text:
        raise ImportRefused("The text contains NUL characters, so this is probably not a text file")
    return text, encoding or "utf-8"


def line_marks(text: str) -> list[Mark]:
    """Lines and paragraphs (blocks between empty lines), without their line ends."""
    out, block, no, par = [], None, 0, 0
    for m in re.finditer(r"([^\r\n]*)(\r\n|\r|\n|\Z)", text):
        if m[0] == "" and m.start() == len(text) and (not text or text[-1] in "\r\n"):
            break
        no += 1
        if m[1].strip():
            out.append(Mark("line", m.start(1), m.end(1), str(no)))
            block = (block[0] if block else m.start(1), m.end(1))
        elif block:
            par += 1
            out.append(Mark("paragraph", *block, str(par)))
            block = None
    if block:
        out.append(Mark("paragraph", *block, str(par + 1)))
    return out


def read_text(data, encoding, legacy) -> Extraction:
    problems: list[Problem] = []
    text, enc = decode_bytes(data, encoding, problems)
    b = TextBuilder()
    b.add(text, "AcadNusx" if legacy else None)
    b.marks = line_marks(text)
    return Extraction("text", "text/plain", b.layers(problems), problems, parameters={"encoding": enc, "legacy": legacy})


ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")               # a backslash before punctuation is Markdown code, not text


def headings(text: str) -> list[tuple[int, int, int, int]]:
    """(level, start of the line, start of the title, end of the title)"""
    return [(len(m[1]), m.start(), m.start(2), m.end(2)) for m in re.finditer(r"(?m)^(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*\r?$", text) if m[2]]


def _section(text: str, wanted: str) -> tuple[int, int, str]:
    """Where one part of a collection stands: from its heading to the next heading of the same or a higher level."""
    found = headings(text)
    titles = [ESCAPE.sub(r"\1", text[s:e]) for _, _, s, e in found]
    if re.fullmatch(r"#\d+", wanted):
        hits = [int(wanted[1:]) - 1] if 0 < int(wanted[1:]) <= len(found) else []
    else:
        hits = [i for i, t in enumerate(titles) if t == wanted]
    if not hits:
        raise ImportRefused(f"There is no heading '{wanted}'. Found: " + "; ".join(f"#{i} {t}" for i, t in enumerate(titles, 1)))
    if len(hits) > 1:
        raise ImportRefused(f"The heading '{wanted}' occurs {len(hits)} times. Give its number: " + ", ".join(f"#{i + 1}" for i in hits))
    i = hits[0]
    return found[i][1], next((h[1] for h in found[i + 1:] if h[0] <= found[i][0]), len(text)), titles[i]


def read_markdown(data, encoding, section=None) -> Extraction:
    problems: list[Problem] = []
    text, enc = decode_bytes(data, encoding, problems)
    parameters = {"encoding": enc}
    if section is not None:
        start, end, title = _section(text, section)
        text, parameters = text[start:end], {**parameters, "section": title, "section_place": [start, end]}
    raw, out, align, at = text, [], [], 0
    for m in [*ESCAPE.finditer(raw), None]:
        stop = m.start() if m else len(raw)
        done = align[-1].end if align else 0
        if stop > at:
            out.append(raw[at:stop])
            align.append(Alignment(done, done + stop - at, at, stop, "copy"))
            done += stop - at
        if m:
            align.append(Alignment(done, done, stop, stop + 1, "markdown:escape"))
            at = stop + 1
    text = "".join(out)
    marks = line_marks(text) + [Mark("heading", s, e, str(level)) for level, _, s, e in headings(text)]
    if raw == text:
        layers = [Layer("diplomatic", "default", raw, marks)]
    else:
        n = sum(a.rule != "copy" for a in align)
        problems.append(Problem("markdown-escapes", "Backslashes that only Markdown needs were left out of the text. The codes of the file are kept as a separate layer", "info", count=n))
        layers = [Layer("diplomatic", "as_encoded", raw), Layer("diplomatic", "default", text, marks, "as_encoded", align)]
    return Extraction("markdown", "text/markdown", layers, problems, parameters=parameters)


def _records(rows, problems) -> TextBuilder:
    b, missing = TextBuilder(), []
    for no, (body, rest) in enumerate(rows, 1):
        if not isinstance(body, str) or not body:
            missing.append(no)
            continue
        b.new_line()
        start = b.pos
        b.add(body)
        b.mark("record", start, label=str(no), value=rest)
    if missing:
        problems.append(Problem("record-without-text", f"Records without text were left out, the first is number {missing[0]}", count=len(missing)))
    return b


def _choose(names, wanted, what):
    if wanted is not None:
        if wanted not in names:
            raise ImportRefused(f"There is no {what} '{wanted}'. Found: {', '.join(names)}")
        return wanted
    if "text" in names:
        return "text"
    if len(names) == 1:
        return names[0]
    raise ImportRefused(f"Say which {what} holds the text. Found: {', '.join(names)}")


def read_csv(data, encoding, field, delimiter) -> Extraction:
    problems: list[Problem] = []
    text, enc = decode_bytes(data, encoding, problems)
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    names = [n for n in reader.fieldnames or []]
    if len(set(names)) != len(names):
        raise ImportRefused("Two columns have the same name")
    f = _choose(names, field, "column")
    rows = []
    for r in reader:
        if None in r or None in r.values():
            raise ImportRefused(f"Line {reader.line_num} does not have {len(names)} columns")
        rows.append((r[f], {k: v for k, v in r.items() if k != f}))
    return Extraction("csv", "text/csv", _records(rows, problems).layers(problems), problems, parameters={"encoding": enc, "text_field": f})


def read_json(data, encoding, field, lines) -> Extraction:
    problems: list[Problem] = []
    text, enc = decode_bytes(data, encoding, problems)
    try:
        doc = [json.loads(l) for l in text.splitlines() if l.strip()] if lines else json.loads(text)
    except json.JSONDecodeError as e:
        raise ImportRefused(f"The JSON is damaged: {e}") from None
    items = doc if isinstance(doc, list) else [doc]
    if not items or not all(isinstance(i, dict) for i in items):
        raise ImportRefused("Expected an object or a list of objects")
    names = list(dict.fromkeys(k for i in items for k, v in i.items() if isinstance(v, str)))
    if not names:
        raise ImportRefused("No text value found in the objects")
    f = _choose(names, field, "key")
    rows = [(i.get(f), {k: v for k, v in i.items() if k != f}) for i in items]
    return Extraction("json", "application/json", _records(rows, problems).layers(problems), problems, parameters={"encoding": enc, "text_field": f})
