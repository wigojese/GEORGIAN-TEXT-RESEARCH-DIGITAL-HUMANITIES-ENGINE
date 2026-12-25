"""TEI files of stored texts and stored comparisons. A text leaves only if its rights record allows it."""
import re

from ..ingestion import tei as reader
from ..ingestion.markup import parse_xml
from ..ingestion.model import Alignment, Mark
from ..runs import Refused
from ..study import load
from . import apparatus, collate, tei


def _allowed(conn, documents):
    closed = [r[0] for r in conn.execute("SELECT d.id FROM document d JOIN rights_record x ON x.id=d.rights_id WHERE d.id = ANY(%s) AND NOT x.may_export_text ORDER BY 1", (list(documents),))]
    if closed:
        raise Refused(f"The rights record does not allow the export of the text of document(s) {', '.join(map(str, closed))}")


def _meta(conn, document: int) -> dict:
    title, rights, witness = conn.execute("SELECT d.title, to_jsonb(r), d.witness_id FROM document d JOIN rights_record r ON r.id=d.rights_id WHERE d.id=%s", (document,)).fetchone()
    rows = conn.execute("SELECT property, value->'value', certainty, source_note, date_from, date_to FROM document_metadata WHERE subject_id=%s AND batch_id=last_batch ORDER BY id", (document,)).fetchall()
    return {"title": title, "rights": rights, "statements": [dict(zip(("field", "value", "certainty", "source", "from", "to"), r)) for r in rows],
            "parts": [dict(zip(("kind", "locus", "hand", "note"), r)) for r in conn.execute("SELECT kind, locus, hand_label, note FROM witness_part WHERE witness_id=%s ORDER BY ord", (witness,))]}


def _marks(conn, rid) -> list[Mark]:
    return [Mark(*r) for r in conn.execute("SELECT g.kind, g.start_pos, g.end_pos, g.label, g.value FROM segment g JOIN segment_set s ON s.id=g.segment_set_id WHERE g.representation_id=%s AND s.origin='A_source' ORDER BY g.start_pos, g.end_pos DESC, g.id", (rid,))]


def document(conn, number: int, *, layer="corrected", variant=None, characters=False) -> bytes:
    """The text of the source with its marks, beside it the corrected or a normalized layer if there is one."""
    row = conn.execute("""SELECT r.id, r.body, f.media_type FROM representation r JOIN document_version v ON v.id=r.document_version_id JOIN source_file f ON f.id=v.source_file_id
        WHERE v.document_id=%s AND r.layer='diplomatic' AND r.variant<>'as_encoded' ORDER BY v.version_no DESC, r.id DESC LIMIT 1""", (number,)).fetchone()
    if row is None:
        raise Refused(f"There is no document {number} with a text")
    _allowed(conn, [number])
    rid, body, media = row
    second = conn.execute("SELECT id, body FROM representation WHERE derived_from_id=%s AND layer::text=%s AND (%s::text IS NULL OR variant=%s) ORDER BY id DESC LIMIT 1", (rid, layer, variant, variant)).fetchone()
    if second is None and layer != "corrected":
        raise Refused(f"Document {number} has no {layer} layer" + (f" '{variant}'" if variant else "") + " made directly from its source text")
    marks, meta, from_tei = _marks(conn, rid), _meta(conn, number), media == "application/tei+xml"
    if characters:
        run = conn.execute("SELECT r.id FROM analysis_run r JOIN method m ON m.id=r.method_id JOIN run_input i ON i.run_id=r.id WHERE m.code='mentions' AND r.status='succeeded' AND i.representation_id=%s ORDER BY r.id DESC LIMIT 1", (rid,)).fetchone()
        if run is None:
            raise Refused(f"Document {number} has no register of characters on its source text")
        meta["people"] = [(f"person{i}", n, d) for i, n, d in conn.execute("SELECT DISTINCT e.id, e.preferred_label, e.description FROM mention m JOIN entity e ON e.id=m.entity_id WHERE m.run_id=%s ORDER BY e.id", (run[0],))]
        marks += [Mark("persName", s, e, None, {"ref": f"#person{i}"}) for i, s, e in conn.execute("SELECT entity_id, start_pos, end_pos FROM mention WHERE run_id=%s AND entity_id IS NOT NULL ORDER BY start_pos", (run[0],))]
    if second:
        second = second[1], _marks(conn, second[0]), [Alignment(*a) for a in conn.execute("SELECT start_pos, end_pos, parent_start, parent_end, coalesce(rule,'') FROM representation_alignment WHERE representation_id=%s ORDER BY ord", (second[0],))]
    data = tei.document(meta, body, marks if from_tei else [Mark(m.kind, m.start, m.end, m.label, m.value if m.kind == "persName" else None) for m in marks], second, layer=layer, from_tei=from_tei)
    _same(reader.read_tei(parse_xml(data)).main.text, body, "The TEI file")
    return data


def _letters(s: str) -> str:
    return re.sub(r"[\W_]+", "", s)


def _same(got: str, wanted: str, what: str):
    """Nothing leaves before it was read back."""
    if _letters(got) != _letters(wanted):
        raise RuntimeError(f"{what} does not give back the stored text. Nothing was written; please report this")


def comparison(conn, run_id: int, *, lead: str | None = None) -> bytes:
    """All witnesses of a stored comparison in one file, with the judgements of persons as notes."""
    apparatus._run(conn, run_id)
    targets = conn.execute("SELECT parameters->'targets' FROM analysis_run WHERE id=%s", (run_id,)).fetchone()[0]
    texts = {labels["siglum"]: load(conn, tz, labels=labels) for tz, labels, *_ in targets}
    _allowed(conn, [t.document for t in texts.values()])
    lead = lead or max(texts, key=lambda s: len(texts[s].words))
    if lead not in texts:
        raise Refused(f"There is no witness '{lead}'. Witnesses: {', '.join(texts)}")
    r = collate.collate({s: t.series() for s, t in texts.items()})
    bodies = {s: conn.execute("SELECT body FROM representation WHERE id=%s", (t.representation,)).fetchone()[0] for s, t in texts.items()}
    about = {}
    for s, t in texts.items():
        m = _meta(conn, t.document)
        find = lambda f: next((str(x["value"]) for x in m["statements"] if x["field"] == f and x["value"]), None)
        about[s] = {"title": m["title"], "kind": conn.execute("SELECT w.kind FROM document d JOIN witness w ON w.id=d.witness_id WHERE d.id=%s", (t.document,)).fetchone()[0].replace("_", " "), "holder": find("archive"), "shelfmark": find("shelfmark")}
    meta = _meta(conn, texts[lead].document)
    meta["statements"] = [x for x in meta["statements"] if x["field"] in ("author", "attributed_author", "composition_date")]
    data = tei.apparatus(meta, r, bodies, {s: [(w.start, w.end) for w in t.words] for s, t in texts.items()}, about, lead=lead, judgements=apparatus.judgements(conn, run_id))
    root = parse_xml(data)
    digits = re.compile(r"\d+")                        # numbers between the words belong to the lead witness
    for s, t in texts.items():
        _same(digits.sub("", reader.read_tei(root, s).main.text), digits.sub("", " ".join(t.series())), f"Witness {s}")
    return data


