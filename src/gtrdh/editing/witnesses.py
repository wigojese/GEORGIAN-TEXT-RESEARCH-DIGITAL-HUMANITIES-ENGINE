"""Which stored texts are witnesses of one work, by which sign, and what kind of thing each witness is.

Date, holder and shelfmark of a witness are ordinary metadata with a source (gtrdh metadata set). The register does not repeat them.
"""
from ..runs import Refused, recorded
from ..texts import method

REGISTER = method("witness-register", "Register of the witnesses of a text", "tested", "Which texts are witnesses of one work?", "sign, kind, parts, model of a copy, pages", "a person has decided that the texts belong together",
                  "a retelling or another redaction is not a witness of the same text", "the register says nothing about which witness is older or better")
KINDS = ("manuscript", "inscription", "printed_edition", "critical_edition", "modern_transcription", "digital_edition", "treebank", "unknown")
PARTS = ("production_unit", "undertext", "overtext", "replacement_leaves", "colophon", "later_note", "later_correction")
FIELDS = {"document", "siglum", "kind", "based_on", "note", "parts", "pages"}

TEMPLATE = """# Texts that are witnesses of one work: manuscripts, editions, transcriptions.
# Date, holder and shelfmark belong into the metadata of each text: gtrdh metadata set ID FILE
work: ''             # title of the work
source: ''           # how you know that these are witnesses of the same text
witnesses:
  - document: 0      # number of the text in the program
    siglum: A        # short sign, letters and digits
    kind: unknown    # manuscript, inscription, printed_edition, critical_edition, modern_transcription, digital_edition, treebank, unknown
    based_on:        # sign of the witness it was copied or edited from, if this is known
    note: ''
    parts: []        # {kind: replacement_leaves, locus: '12r-15v', hand: B, note: ''}
    pages: []        # {folio: 12r, iiif: 'https://...'}
"""


def _check(conn, sheet):
    rows = sheet.get("witnesses") or []
    if len(rows) < 2:
        raise Refused("A register needs at least two witnesses")
    if not (sheet.get("work") or "").strip() or not (sheet.get("source") or "").strip():
        raise Refused("Give the title of the work, and in 'source' how you know that the texts belong together")
    signs, docs = [str(w.get("siglum") or "") for w in rows], [w.get("document") for w in rows]
    if not all(s.isalnum() and s[0].isalpha() for s in signs if s) or "" in signs or len(set(signs)) < len(signs):
        raise Refused("Every witness needs its own sign of letters and digits that begins with a letter")
    if len(set(docs)) < len(docs):
        raise Refused("A document stands twice in the register")
    for w in rows:
        if extra := set(w) - FIELDS:
            raise Refused(f"{w['siglum']} has unknown fields: {', '.join(sorted(extra))}. Date, holder and shelfmark belong into the metadata")
        if w.get("kind", "unknown") not in KINDS:
            raise Refused(f"kind is one of: {', '.join(KINDS)}")
        if w.get("based_on") and (w["based_on"] not in signs or w["based_on"] == w["siglum"]):
            raise Refused(f"{w['siglum']} is based on '{w['based_on']}', which is not another witness of the list")
        for p in w.get("parts") or []:
            if p.get("kind") not in PARTS or not p.get("locus"):
                raise Refused(f"A part needs a locus and a kind: {', '.join(PARTS)}")
        if conn.execute("SELECT 1 FROM document WHERE id=%s", (w["document"],)).fetchone() is None:
            raise Refused(f"There is no document {w['document']}")


def add(conn, sheet: dict, *, by: str) -> int:
    """Join the texts as witnesses of one work. The register is stored as a run, so earlier versions stay readable."""
    _check(conn, sheet)
    rows = sheet["witnesses"]
    place = {d: (w, x, k) for d, w, x, k in conn.execute("SELECT d.id, w.id, w.expression_id, x.work_id FROM document d JOIN witness w ON w.id=d.witness_id JOIN expression x ON x.id=w.expression_id WHERE d.id = ANY(%s)", ([w["document"] for w in rows],))}
    target = place[rows[0]["document"]]
    for w in rows[1:]:
        if place[w["document"]][2] != target[2] and conn.execute("SELECT 1 FROM entity WHERE work_id=%s LIMIT 1", (place[w["document"]][2],)).fetchone():
            raise Refused(f"Document {w['document']} has a register of characters. Name it first in the list, so that the characters stay with their work")
    with recorded(conn, REGISTER, f"Witnesses of {sheet['work']}", by=by, parameters={"register": sheet}) as run:
        conn.execute("UPDATE work SET title=%s WHERE id=%s", (sheet["work"].strip(), target[2]))
        ids = {w["siglum"]: place[w["document"]][0] for w in rows}
        for w in rows:
            i = ids[w["siglum"]]
            conn.execute("UPDATE witness SET expression_id=%s, siglum=%s, kind=%s, based_on_id=%s, note=%s WHERE id=%s", (target[1], w["siglum"], w.get("kind", "unknown"), ids.get(w.get("based_on")), w.get("note") or None, i))
            for n, p in enumerate(w.get("parts") or [], 1):
                conn.execute("INSERT INTO witness_part (witness_id, ord, kind, locus, hand_label, note) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (witness_id, ord) DO UPDATE SET kind=excluded.kind, locus=excluded.locus, hand_label=excluded.hand_label, note=excluded.note",
                             (i, n, p["kind"], str(p["locus"]), p.get("hand"), p.get("note")))
            for p in w.get("pages") or []:
                conn.execute("INSERT INTO page_image (witness_id, folio, iiif_url) SELECT %s,%s,%s WHERE NOT EXISTS (SELECT 1 FROM page_image WHERE witness_id=%s AND folio=%s AND iiif_url IS NOT DISTINCT FROM %s)", (i, str(p.get("folio") or ""), p.get("iiif"), i, str(p.get("folio") or ""), p.get("iiif")))
        run.notes["work"] = target[2]
    return run.id


def listing(conn) -> list[dict]:
    """Works with more than one witness."""
    out: dict[int, dict] = {}
    for work, title, doc, name, sign, kind, model, note, words in conn.execute("""SELECT k.id, k.title, d.id, d.title, w.siglum, w.kind, m.siglum, w.note, (SELECT max(length(r.body)) FROM document_version v JOIN representation r ON r.document_version_id=v.id WHERE v.document_id=d.id)
            FROM work k JOIN expression x ON x.work_id=k.id JOIN witness w ON w.expression_id=x.id JOIN document d ON d.witness_id=w.id LEFT JOIN witness m ON m.id=w.based_on_id
            WHERE (SELECT count(*) FROM witness y WHERE y.expression_id=x.id) > 1 ORDER BY k.id, w.siglum"""):
        out.setdefault(work, {"work": work, "title": title, "witnesses": []})["witnesses"].append({"siglum": sign, "document": doc, "title": name, "kind": kind, "based_on": model, "note": note, "characters": words})
    return list(out.values())


def signs(conn, documents) -> dict[int, str]:
    return dict(conn.execute("SELECT d.id, w.siglum FROM document d JOIN witness w ON w.id=d.witness_id WHERE d.id = ANY(%s) AND w.siglum IS NOT NULL", (list(documents),)).fetchall())
