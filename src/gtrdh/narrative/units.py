"""Divisions and marks made by a person who read the text.

Every pass is a set of its own and is never changed. A second opinion, also of the same person, is another set, so two readings can be compared.
"""
import numpy as np
import yaml
from psycopg.types.json import Jsonb

from ..places import locate
from ..preprocess import find_tokenization
from ..runs import Refused, agent
from . import divisions

# Labels, not a theory: the guideline of each set says what they mean there. A scheme of one's own begins with "own:".
SCHEMES = {
    "parts": ("chapter", "episode", "scene", "non-scene", "frame"),
    "tempo": ("scene", "summary", "ellipsis", "pause", "stretch"),
    "order": ("present", "analepsis", "prolepsis", "simultaneous", "unclear"),
    "repetition": ("once", "repeated", "habitual", "unclear"),
    "levels": ("main", "embedded", "frame", "unclear"),
    "narrator": ("first-person", "third-person", "we", "unclear"),
    "perspective": ("knows-more", "bound-to-character", "outside", "unclear"),
    "reliability": ("doubtful", "contradicts-itself", "admits-not-knowing"),
    "speech": ("direct", "indirect", "free-indirect", "reported-act", "thought"),
    "description": ("description", "commentary", "action", "dialogue"),
    "events": ("change-of-state", "process", "state", "non-event"),
    "plot": ("opening", "complication", "turning-point", "climax", "resolution", "closing"),
}
VALUES = ("note", "certainty", "holder", "level", "story_order", "title")


def _text(conn, document):
    tz, rid, *_ = find_tokenization(conn, document)
    return tz, rid, conn.execute("SELECT body FROM representation WHERE id=%s", (rid,)).fetchone()[0]


def add(conn, document: int, sheet: dict, *, by: str) -> int:
    scheme, marks = str(sheet.get("scheme") or ""), sheet.get("marks") or []
    if scheme not in SCHEMES and not scheme.startswith("own:"):
        raise Refused(f"Unknown scheme '{scheme}'. Use one of: {', '.join(SCHEMES)}, or own:NAME")
    if not (sheet.get("guideline") or "").strip():
        raise Refused("Say in 'guideline' by which rule you divided the text. Without it nobody can repeat or compare the reading")
    if not marks:
        raise Refused("The file has no marks")
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    _, rid, body = _text(conn, document)
    placed = []
    for i, m in enumerate(marks, 1):
        if set(m) - {"kind", "from", "to", "nth", "start", "end", *VALUES}:
            raise Refused(f"Mark {i} has unknown fields: {', '.join(sorted(set(m) - {'kind', 'from', 'to', 'nth', 'start', 'end', *VALUES}))}")
        if scheme in SCHEMES and m.get("kind") not in SCHEMES[scheme]:
            raise Refused(f"Mark {i}: '{m.get('kind')}' is not a label of '{scheme}'. Labels: {', '.join(SCHEMES[scheme])}")
        try:
            placed.append((*locate(body, m), m))
        except Refused as e:
            raise Refused(f"Mark {i}: {e}") from e
    placed.sort(key=lambda x: (x[0], -(x[1] or 0)))
    starts = [s for s, *_ in placed]
    with conn.transaction():
        sid = conn.execute("INSERT INTO segment_set (representation_id, scheme, scheme_version, origin, annotator_id, is_draft, guideline) VALUES (%s,%s,'1','F_human_annotation',%s,false,%s) RETURNING id", (rid, f"marks:{scheme}", agent(conn, by), sheet["guideline"])).fetchone()[0]
        for i, (s, e, m) in enumerate(placed):         # an open end reaches the next mark
            if e is None:
                e = next((x for x in starts if x > s), len(body))
                e = s + len(body[s:e].rstrip()) if e < len(body) else e
            conn.execute("INSERT INTO segment (segment_set_id, representation_id, kind, ord, label, value, start_pos, end_pos) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (sid, rid, m["kind"], i + 1, m.get("title"), Jsonb({k: m[k] for k in VALUES if m.get(k) is not None}), s, e))
    conn.commit()
    return sid


def show(conn, set_id: int) -> dict:
    row = conn.execute("""SELECT s.scheme, s.guideline, s.origin::text, a.preferred_name, s.representation_id, d.id, x.may_show_full, x.snippet_chars FROM segment_set s LEFT JOIN agent a ON a.id=s.annotator_id JOIN representation r ON r.id=s.representation_id
        JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id JOIN rights_record x ON x.id=d.rights_id WHERE s.id=%s AND s.scheme LIKE 'marks:%%'""", (set_id,)).fetchone()
    if row is None:
        raise Refused(f"There is no set of marks {set_id}")
    body = conn.execute("SELECT body FROM representation WHERE id=%s", (row[4],)).fetchone()[0]
    n = 60 if row[6] else min(60, row[7])
    marks = [{"kind": k, "start": s, "end": e, "title": l, "value": v or {}, "begins": " ".join(body[s:min(e, s + n)].split())} for k, l, v, s, e in conn.execute("SELECT kind, label, value, start_pos, end_pos FROM segment WHERE segment_set_id=%s ORDER BY start_pos, end_pos DESC, id", (set_id,))]
    return {"set": set_id, "document": row[5], "representation": row[4], "scheme": row[0].removeprefix("marks:"), "guideline": row[1], "origin": row[2], "by": row[3], "marks": marks}


def sets(conn, document: int) -> list[dict]:
    rows = conn.execute("""SELECT s.id, s.scheme, a.preferred_name, (SELECT count(*) FROM segment g WHERE g.segment_set_id=s.id) FROM segment_set s LEFT JOIN agent a ON a.id=s.annotator_id JOIN representation r ON r.id=s.representation_id
        JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s AND s.scheme LIKE 'marks:%%' ORDER BY s.id""", (document,)).fetchall()
    return [{"set": i, "scheme": s.removeprefix("marks:"), "by": b, "marks": n} for i, s, b, n in rows]


def compare(conn, a: int, b: int, tolerance=20) -> dict:
    """Agreement word by word (Cohen's kappa) and on borders. A long unit weighs more than a short one in the first, not in the second."""
    x, y = show(conn, a), show(conn, b)
    if x["representation"] != y["representation"] or x["scheme"] != y["scheme"]:
        raise Refused("Only sets of one scheme on the same text layer can be compared")
    words = np.array([r[0] for r in conn.execute("SELECT start_pos FROM token WHERE tokenization_id=(SELECT max(id) FROM tokenization WHERE representation_id=%s) AND kind='word' ORDER BY ord", (x["representation"],))])
    labels, borders = [], []
    for s in (x, y):
        l = np.full(len(words), "", dtype=object)
        for m in s["marks"]:                           # the inner mark covers the outer one
            l[(words >= m["start"]) & (words < m["end"])] = m["kind"]
        labels.append(l)
        borders.append(sorted({int(np.searchsorted(words, m["start"])) for m in s["marks"]}))
    same = float((labels[0] == labels[1]).mean())
    by_chance = float(sum((labels[0] == k).mean() * (labels[1] == k).mean() for k in set(labels[0]) | set(labels[1])))
    r = divisions.agreement(borders[1], borders[0], list(range(len(words) + 1)), tolerance)
    exact = divisions.agreement(borders[1], borders[0], list(range(len(words) + 1)), 0)
    return {"sets": [a, b], "by": [x["by"], y["by"]], "scheme": x["scheme"], "words": len(words), "same_label": same, "kappa": 1.0 if same == 1 else (same - by_chance) / (1 - by_chance), "borders": [len(borders[0]), len(borders[1])],
            "borders_shared": round((exact["found"] or 0) * len(borders[0])), "borders_shared_within": {"words": tolerance, "count": round((r["found"] or 0) * len(borders[0]))}, "window_diff": r["window_diff"], "same_person": x["by"] == y["by"]}


def template(conn, document: int, scheme="parts") -> str:
    """A file to fill in: headings of the text, or proposed borders where it has none."""
    if scheme not in SCHEMES:
        raise Refused(f"Unknown scheme '{scheme}'. Use one of: {', '.join(SCHEMES)}")
    _, _, body = _text(conn, document)
    full, n = conn.execute("SELECT x.may_show_full, x.snippet_chars FROM document d JOIN rights_record x ON x.id=d.rights_id WHERE d.id=%s", (document,)).fetchone()
    found = divisions.chapters(body)
    starts, why = ([s for s, _ in found], "a heading of the text") if len(found) > 1 else ([0] + [b["start"] for b in divisions.propose(body)["borders"]], "PROPOSED by the program, check it")
    out = [f"# Document {document}. Labels: {', '.join(SCHEMES[scheme])}", "# Move, delete or add marks. Instead of start you may write from: and to: with words of the text.", f"# Further fields: {', '.join(VALUES)}", f"scheme: {scheme}", "guideline: ''   # by which rule do you divide?", "marks:"]
    for s in starts:
        out += [f"  - start: {s}   # {why}: " + " ".join(body[s:s + (50 if full else min(50, n))].split()), "    kind: ''"]
    return "\n".join(out) + "\n"


def read(path) -> dict:
    with open(path, encoding="utf-8") as f:
        sheet = yaml.safe_load(f)
    if not isinstance(sheet, dict):
        raise Refused("The file does not hold scheme, guideline and marks")
    return sheet
