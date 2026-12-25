"""Word lists of themes and motifs, written by a researcher. A word on the list is a trace of a theme, not the theme."""
import re

from ..runs import Refused, recorded
from ..texts import method
from .reuse import folder

KINDS = ("theme", "motif", "place")
LIST = method("theme-list", "List of words for themes and motifs", "tested", "Which words are taken as traces of which theme or motif?", "words, beginnings of words, phrases", "the person who made the list knows the language of the period",
              "a word may mean something else in another century", "a theme without any of these words is not found; a word may stand there in another meaning")


def check(sheet: dict) -> list[dict]:
    if not (sheet.get("guideline") or "").strip():
        raise Refused("Say in 'guideline' how the words were chosen and from which period. A modern idea may not exist in an old text")
    entries = sheet.get("entries") or []
    if not entries:
        raise Refused("The list has no entries")
    out, seen = [], set()
    for e in entries:
        name = str(e.get("name") or "").strip()
        if extra := set(e) - {"name", "kind", "words", "not", "meaning", "period", "source", "at", "uncertainty"}:
            raise Refused(f"'{name}' has unknown fields: {', '.join(sorted(extra))}")
        if not name or name in seen:
            raise Refused(f"'{name}' stands twice in the list" if name else "An entry has no name")
        if e.get("kind", "theme") not in KINDS:
            raise Refused(f"'{name}': kind is theme, motif or place")
        if "at" in e:
            at = e["at"]
            if e.get("kind") != "place" or not (isinstance(at, list) and len(at) == 2 and all(isinstance(v, (int, float)) for v in at) and -180 <= at[0] <= 180 and -90 <= at[1] <= 90):
                raise Refused(f"'{name}': at is [longitude, latitude] of a place, in degrees")
            if not e.get("source") or not e.get("uncertainty"):
                raise Refused(f"'{name}': a position needs its source and how uncertain it is")
        if not e.get("words"):
            raise Refused(f"'{name}' has no words")
        for w in [*e["words"], *(e.get("not") or [])]:
            if any(len(p.rstrip("*")) < 2 or "*" in p.rstrip("*") for p in str(w).split()) or not str(w).split():
                raise Refused(f"'{name}': '{w}' is too short, or has a star in the middle. Write სიკვდილ* for all words that begin so")
        seen.add(name)
        out.append({**e, "name": name, "kind": e.get("kind", "theme")})
    return out


def _pattern(p: str, fold):
    return [(fold(x.rstrip("*")), x.endswith("*")) for x in re.split(r"\s+", str(p).strip())]


def occurrences(words: list[str], entries: list[dict]) -> list[dict]:
    """Places as word numbers, last word included. Old and new spellings of a word are the same here."""
    fold = folder()
    text, out = [fold(w) for w in words], []
    fits = lambda w, p: w.startswith(p[0]) if p[1] else w == p[0]
    known: dict[str, list] = {}                        # which patterns can begin with this word
    first = [(k, _pattern(p, fold)) for k, e in enumerate(entries) for p in e["words"]]
    barred = [[_pattern(p, fold)[0] for p in e.get("not") or []] for e in entries]
    for i, w in enumerate(text):
        if w not in known:
            known[w] = [(k, p) for k, p in first if fits(w, p[0]) and not any(fits(w, b) for b in barred[k])]
        best: dict[int, int] = {}
        for k, p in known[w]:
            if i + len(p) <= len(text) and all(fits(text[i + d], x) for d, x in enumerate(p)):
                best[k] = max(best.get(k, 0), len(p))
        out += [{"entry": entries[k]["name"], "first": i, "last": i + n - 1, "form": " ".join(words[i:i + n])} for k, n in sorted(best.items())]
    return out


def add(conn, sheet: dict, *, by: str) -> int:
    """Store a list. It gets a number and never changes; a better list is a new one."""
    entries = check(sheet)
    with recorded(conn, LIST, f"List {sheet.get('name') or 'without a name'}", by=by, parameters={"list": {**sheet, "entries": entries}}) as run:
        for e in entries:
            conn.execute("INSERT INTO entity (kind, preferred_label, description) VALUES (%s,%s,%s) ON CONFLICT (kind, preferred_label) WHERE work_id IS NULL DO NOTHING", (e["kind"], e["name"], e.get("meaning")))
    return run.id


def get(conn, number: int) -> dict:
    """0 means the newest list."""
    row = conn.execute("SELECT r.id, r.parameters->'list', a.preferred_name FROM analysis_run r JOIN method m ON m.id=r.method_id LEFT JOIN agent a ON a.id=r.started_by WHERE m.code='theme-list' AND r.status='succeeded' AND (%s=0 OR r.id=%s) ORDER BY r.id DESC LIMIT 1", (number, number)).fetchone()
    if row is None:
        raise Refused("There is no such list of themes. Begin with: gtrdh theme template, then gtrdh theme add FILE")
    return {"number": row[0], "by": row[2], **row[1]}


def listing(conn) -> list[dict]:
    return [dict(zip(("list", "name", "by", "entries"), r)) for r in conn.execute("SELECT r.id, r.parameters->'list'->>'name', a.preferred_name, jsonb_array_length(r.parameters->'list'->'entries') FROM analysis_run r JOIN method m ON m.id=r.method_id LEFT JOIN agent a ON a.id=r.started_by WHERE m.code='theme-list' AND r.status='succeeded' ORDER BY r.id")]


TEMPLATE = """# A list of words that you take as traces of a theme or motif.
# სიკვდილ* means every word that begins so. Two or more words make a phrase. Old and new spellings with ჳ, ჲ, ჱ, ჴ are joined by the program,
# but add forms such as სიკუდილ* yourself: უ before a consonant is not joined.
name: ''
guideline: ''        # how you chose the words, for which period, and what you leave out
entries:
  - name: ''
    kind: theme      # or motif, or place
    words: []
    not: []          # words that begin the same way but mean something else
    meaning: ''
# A place may have a position:   at: [44.72, 41.84]   (longitude, latitude), with source and uncertainty.
# It is shown on a map and leaves as GeoJSON. The name of a place may mean another place in an old text.
"""
