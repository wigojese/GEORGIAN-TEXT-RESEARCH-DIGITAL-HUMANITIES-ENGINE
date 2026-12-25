"""Links between passages of two texts: from an analysis or by hand, with class, direction and a person's decision."""
import psycopg

from .. import claims
from ..runs import Refused, agent

CLASSES = ("exact_quotation", "near_quotation", "shared_expression", "paraphrase", "shared_motif", "common_source", "translation", "possible_borrowing", "demonstrable_borrowing")
DIRECTIONS = ("a_from_b", "b_from_a", "common_source", "undecided")


def _rows(conn, run_id):
    row = conn.execute("SELECT x.payload FROM run_result x JOIN analysis_run r ON r.id=x.run_id JOIN method m ON m.id=r.method_id WHERE r.id=%s AND m.code='reuse' AND r.status='succeeded' AND x.kind='passages'", (run_id,)).fetchone()
    if row is None:
        raise Refused(f"Run {run_id} is not a finished 'reuse' analysis")
    return [dict(zip(row[0]["columns"], r)) for r in row[0]["rows"]]


def _layers(conn, run_id) -> dict[int, tuple]:
    """The exact text layer each document had in the run."""
    return {d: (r, full, n) for d, r, full, n in conn.execute("""SELECT d.id, r.id, x.may_show_full, x.snippet_chars FROM run_input i JOIN representation r ON r.id=i.representation_id JOIN document_version v ON v.id=r.document_version_id
        JOIN document d ON d.id=v.document_id JOIN rights_record x ON x.id=d.rights_id WHERE i.run_id=%s""", (run_id,))}


def passages(conn, run_id: int, *, document=None, limit=50, offset=0) -> list[dict]:
    rows, layers = [(i, r) for i, r in enumerate(_rows(conn, run_id), 1) if document in (None, r["document"], r["other_document"])], _layers(conn, run_id)
    title = dict(conn.execute("SELECT id, title FROM document WHERE id = ANY(%s)", (list(layers),)).fetchall())

    def quote(d, s, e):
        rid, full, n = layers[d]
        return claims.shown(" ".join(conn.execute("SELECT substr(body, %s, %s) FROM representation WHERE id=%s", (s + 1, e - s, rid)).fetchone()[0].split()), full, n)
    return [{"row": i, **r, "title": title[r["document"]], "quote": quote(r["document"], r["start"], r["end"]), "other_title": title[r["other_document"]], "other_quote": quote(r["other_document"], r["other_start"], r["other_end"])} for i, r in rows[offset:offset + limit]]


def _evidence(conn, rid, s, e):
    body = conn.execute("SELECT substr(body, %s, %s) FROM representation WHERE id=%s", (s + 1, e - s, rid)).fetchone()[0]
    return conn.execute("INSERT INTO evidence (kind, representation_id, start_pos, end_pos, quote) VALUES ('text_span',%s,%s,%s,%s) RETURNING id", (rid, s, e, body)).fetchone()[0]


def _check(kind, direction, note):
    if kind not in CLASSES:
        raise Refused(f"class is one of: {', '.join(CLASSES)}")
    if direction not in DIRECTIONS:
        raise Refused(f"direction is one of: {', '.join(DIRECTIONS)}")
    if (direction != "undecided" or kind == "demonstrable_borrowing") and not (note or "").strip():
        raise Refused("Who took from whom needs a reason: give a note")


def keep(conn, run_id: int, row: int, *, by: str) -> int:
    """Take one passage of a 'reuse' run into the collection of links, as proposed."""
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    rows, layers = _rows(conn, run_id), _layers(conn, run_id)
    if not 1 <= row <= len(rows):
        raise Refused(f"Run {run_id} has passages 1 to {len(rows)}")
    r = rows[row - 1]
    a, b = (layers[r["document"]][0], r["start"], r["end"]), (layers[r["other_document"]][0], r["other_start"], r["other_end"])
    if old := conn.execute("SELECT l.id FROM text_link l JOIN evidence a ON a.id=l.a_evidence_id JOIN evidence b ON b.id=l.b_evidence_id WHERE (a.representation_id, a.start_pos, a.end_pos)=(%s,%s,%s) AND (b.representation_id, b.start_pos, b.end_pos)=(%s,%s,%s)", (*a, *b)).fetchone():
        raise Refused(f"This passage is already link {old[0]}")
    with conn.transaction():
        n = conn.execute("INSERT INTO text_link (a_evidence_id, b_evidence_id, class, score, origin, run_id, recorded_by) VALUES (%s,%s,%s,%s,'B_measurement',%s,%s) RETURNING id", (_evidence(conn, *a), _evidence(conn, *b), r["class"], r["score"], run_id, agent(conn, by))).fetchone()[0]
    conn.commit()
    return n


def add(conn, sheet: dict, *, by: str) -> int:
    """A link that a reader found: class, passages a and b by quotation, note, and direction if there is a reason for it."""
    kind, direction, ai = sheet.get("class"), sheet.get("direction", "undecided"), sheet.get("ai")
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    _check(kind, direction, sheet.get("note"))
    if ai and kind == "demonstrable_borrowing":
        raise Refused("A language model cannot prove a borrowing. Propose possible_borrowing; a person decides")
    if any(not (sheet.get(x) or {}).get("document") for x in "ab"):
        raise Refused("Give a and b, each with document, from and to")

    def store(run_id):
        a, b = claims.passage(conn, sheet["a"]["document"], sheet["a"]), claims.passage(conn, sheet["b"]["document"], sheet["b"])
        return conn.execute("INSERT INTO text_link (a_evidence_id, b_evidence_id, class, origin, run_id, direction, note, recorded_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                            (a, b, kind, "E_llm_interpretation" if ai else "F_human_annotation", run_id, direction, sheet.get("note"), agent(conn, by))).fetchone()[0]
    if ai:
        with claims.model_run(conn, ai, by=by, inputs=sorted({claims.body_of(conn, sheet[x]["document"])[0] for x in "ab"}), question=f"Link between documents {sheet['a']['document']} and {sheet['b']['document']}") as run:
            return store(run.id)
    with conn.transaction():
        n = store(None)
    conn.commit()
    return n


def listing(conn, document=None) -> list[dict]:
    out = []
    for i, kind, score, origin, status, direction, note, who, run, *sides in conn.execute("""SELECT l.id, l.class, l.score, l.origin::text, l.status::text, l.direction, l.note, g.preferred_name, l.run_id,
              da.id, da.title, a.start_pos, a.end_pos, a.quote, xa.may_show_full, xa.snippet_chars, db.id, db.title, b.start_pos, b.end_pos, b.quote, xb.may_show_full, xb.snippet_chars FROM text_link l LEFT JOIN agent g ON g.id=l.recorded_by
            JOIN evidence a ON a.id=l.a_evidence_id JOIN representation ra ON ra.id=a.representation_id JOIN document_version va ON va.id=ra.document_version_id JOIN document da ON da.id=va.document_id JOIN rights_record xa ON xa.id=da.rights_id
            JOIN evidence b ON b.id=l.b_evidence_id JOIN representation rb ON rb.id=b.representation_id JOIN document_version vb ON vb.id=rb.document_version_id JOIN document db ON db.id=vb.document_id JOIN rights_record xb ON xb.id=db.rights_id
            WHERE %(d)s::bigint IS NULL OR %(d)s IN (da.id, db.id) ORDER BY l.id""", {"d": document}):
        side = lambda x: {"document": x[0], "title": x[1], "place": [x[2], x[3]], "quote": claims.shown(x[4], x[5], x[6])}
        out.append({"id": i, "class": kind, "score": score, "origin": origin, "status": status, "direction": direction, "note": note, "by": who, "run": run, "a": side(sides[:7]), "b": side(sides[7:])})
    return out


def review(conn, link_id: int, decision: str, *, by: str, kind=None, direction=None, note=None):
    if decision not in ("confirmed", "rejected", "revised"):
        raise Refused("The decision is confirmed, rejected or revised")
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    row = conn.execute("SELECT class, direction, note FROM text_link WHERE id=%s", (link_id,)).fetchone()
    if row is None:
        raise Refused(f"There is no link {link_id}")
    kind, direction, note = kind or row[0], direction or row[1], note or row[2]
    _check(kind, direction, note)
    try:
        with conn.transaction():
            conn.execute("INSERT INTO text_link_review (link_id, reviewer_id, decision, note) VALUES (%s,%s,%s,%s)", (link_id, agent(conn, by), decision, note))
            # Once a person has changed the class or named a direction, the statement is that person's.
            conn.execute("UPDATE text_link SET status=%s, class=%s, direction=%s, note=%s, origin=CASE WHEN (class, direction) IS DISTINCT FROM (%s, %s) THEN 'F_human_annotation' ELSE origin END WHERE id=%s", (decision, kind, direction, note, kind, direction, link_id))
        conn.commit()
    except psycopg.errors.RaiseException as e:
        raise Refused(e.diag.message_primary) from e
