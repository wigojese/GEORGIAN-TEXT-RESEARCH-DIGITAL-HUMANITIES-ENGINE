"""Stored comparisons, and what a person says about a reading."""
from ..claims import shown
from ..runs import Refused, agent
from ..study import _results

DIRECTIONS = ("primary", "secondary", "undecided")
KINSHIP = ("conjunctive", "separative", "both", "none")


def _run(conn, run_id):
    if conn.execute("SELECT 1 FROM analysis_run r JOIN method m ON m.id=r.method_id WHERE r.id=%s AND m.code='collation' AND r.status='succeeded'", (run_id,)).fetchone() is None:
        raise Refused(f"Run {run_id} is not a finished 'collation'")
    return _results(conn, run_id)


def _set(conn, run_id):
    row = conn.execute("SELECT id FROM collation_set WHERE run_id=%s", (run_id,)).fetchone()
    return row[0] if row else None


def keep(conn, run_id: int) -> int:
    """Write the places of variation into the tables of the apparatus, so that judgements can refer to them."""
    r = _run(conn, run_id)
    if old := _set(conn, run_id):
        return old
    docs = {w["siglum"]: w["document"] for w in r["witnesses"]}
    found = conn.execute("SELECT DISTINCT w.expression_id FROM document d JOIN witness w ON w.id=d.witness_id WHERE d.id = ANY(%s)", (list(docs.values()),)).fetchall()
    if len(found) != 1:
        raise Refused("These texts are not registered as witnesses of one work. First: gtrdh witness add FILE")
    layer = dict(conn.execute("SELECT v.document_id, r.id FROM run_input i JOIN representation r ON r.id=i.representation_id JOIN document_version v ON v.id=r.document_version_id WHERE i.run_id=%s", (run_id,)).fetchall())
    with conn.transaction():
        n = conn.execute("INSERT INTO collation_set (expression_id, run_id) VALUES (%s,%s) RETURNING id", (found[0][0], run_id)).fetchone()[0]
        for e in r["entries"]:
            entry = conn.execute("INSERT INTO apparatus_entry (collation_id, ord, moved_to) VALUES (%s,%s,%s) RETURNING id", (n, e["entry"], e["moved_to"])).fetchone()[0]
            for x in e["readings"]:
                rid = conn.execute("INSERT INTO reading (entry_id, reading_text, variation) VALUES (%s,%s,%s) RETURNING id", (entry, x["text"], x["class"])).fetchone()[0]
                for s in x["witnesses"]:
                    conn.execute("INSERT INTO reading_witness (reading_id, representation_id, start_pos, end_pos) VALUES (%s,%s,%s,%s)", (rid, layer[docs[s]], *x["places"][s]))
    conn.commit()
    return n


def _reading(conn, set_id, entry, sign):
    rows = conn.execute("""SELECT g.id, g.reading_text FROM apparatus_entry e JOIN reading g ON g.entry_id=e.id JOIN reading_witness y ON y.reading_id=g.id JOIN representation r ON r.id=y.representation_id JOIN document_version v ON v.id=r.document_version_id
        JOIN document d ON d.id=v.document_id JOIN witness w ON w.id=d.witness_id WHERE e.collation_id=%s AND e.ord=%s AND w.siglum=%s""", (set_id, entry, sign)).fetchall()
    if not rows:
        raise Refused(f"There is no reading of {sign} at place {entry}")
    return rows[0]


def judge(conn, run_id: int, entry: int, sign: str, direction: str, *, by: str, reason: str, against: str | None = None, cause=None, kinship=None) -> int:
    """A person says whether the reading of a witness is primary or secondary. Several judgements may stand side by side."""
    if direction not in DIRECTIONS or kinship not in (None, *KINSHIP):
        raise Refused(f"The judgement is one of {', '.join(DIRECTIONS)}; kinship is one of {', '.join(KINSHIP)}")
    if not (reason or "").strip() or not (by or "").strip():
        raise Refused("A judgement needs a reason and the name of the person")
    n = keep(conn, run_id)
    a = _reading(conn, n, entry, sign)
    b = _reading(conn, n, entry, against) if against else None
    if b and b[0] == a[0]:
        raise Refused(f"{sign} and {against} have the same reading at place {entry}")
    j = conn.execute("INSERT INTO variant_judgement (reading_id, against_id, direction, cause, kinship_value, reason, judged_by) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id", (a[0], b[0] if b else None, direction, cause, kinship, reason, agent(conn, by))).fetchone()[0]
    conn.commit()
    return j


def judgements(conn, run_id: int) -> dict[int, list[dict]]:
    out: dict[int, list] = {}
    for e, t, o, d, c, k, reason, who, at in conn.execute("""SELECT e.ord, g.reading_text, o.reading_text, j.direction, j.cause, j.kinship_value, j.reason, a.preferred_name, j.judged_at FROM variant_judgement j JOIN reading g ON g.id=j.reading_id JOIN apparatus_entry e ON e.id=g.entry_id
            JOIN collation_set s ON s.id=e.collation_id JOIN agent a ON a.id=j.judged_by LEFT JOIN reading o ON o.id=j.against_id WHERE s.run_id=%s ORDER BY j.id""", (run_id,)):
        out.setdefault(e, []).append({"reading": t, "against": o, "direction": d, "cause": c, "kinship": k, "reason": reason, "by": who, "at": at})
    return out


def show(conn, run_id: int, *, kinds=None, limit=50, offset=0, around=40) -> dict:
    """Places of variation with some text around them, as far as the rights allow."""
    r = _run(conn, run_id)
    docs = {w["siglum"]: w["document"] for w in r["witnesses"]}
    layer = {d: (rid, full, n) for d, rid, full, n in conn.execute("SELECT v.document_id, r.id, x.may_show_full, x.snippet_chars FROM run_input i JOIN representation r ON r.id=i.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id JOIN rights_record x ON x.id=d.rights_id WHERE i.run_id=%s", (run_id,))}
    rows = [e for e in r["entries"] if not kinds or any(x["class"] in kinds for x in e["readings"])]
    said = judgements(conn, run_id)
    out = []
    for e in rows[offset:offset + limit]:
        s = e["readings"][0]["witnesses"][0]
        a, b = e["readings"][0]["places"][s]
        rid, full, most = layer[docs[s]]
        low, body = max(0, a - around), conn.execute("SELECT substr(body, %s, %s) FROM representation WHERE id=%s", (max(0, a - around) + 1, b - max(0, a - around) + around, layer[docs[s]][0])).fetchone()[0]
        left, right = " ".join(body[:a - low].split()), " ".join(body[b - low:].split())
        fits = full or len(body) <= most
        out.append({"entry": e["entry"], "moved_to": e["moved_to"], "witness": s, "witness_document": docs[s], "place": [a, b], "before": left if fits else None, "after": right if fits else None,
                    "readings": [{**x, "text": shown(x["text"], *min((layer[docs[w]][1:] for w in x["witnesses"]), key=lambda y: (y[0], y[1])))} for x in e["readings"]], "judgements": said.get(e["entry"], [])})
    return {"run": run_id, "witnesses": r["witnesses"], "facts": r["facts"], "total": len(rows), "entries": out}
