"""The register of characters: who there is, by which names, and which relations a passage states.

A person writes the register. Each time it is entered the program looks for the mentions again and keeps both as one run, so an earlier network can always be repeated.
"""
from collections import Counter

import psycopg

from .. import claims
from ..preprocess import find_tokenization
from ..runs import Method, Refused, agent, recorded
from ..study import load
from ..places import locate
from . import names

MENTIONS = Method("mentions", "1", "Mentions of the characters of a register", "tested", "Where do the names of the register stand?", "place, case, person or persons", "a name keeps its stem and takes regular endings",
                  "names that are also common words; one title for several persons", "pronouns and omitted subjects are not found; plural forms are left out")
FIELDS = {"name", "forms", "titles", "kind", "role", "description"}
RELATION = {"from", "to", "type", "detail", "passage", "nth", "start", "end", "certainty", "during", "note"}


def _check(conn, sheet):
    people = sheet.get("characters") or []
    if not people:
        raise Refused("The register has no characters")
    seen = set()
    for c in people:
        if not c.get("name") or set(c) - FIELDS:
            raise Refused(f"A character needs a name and may have {', '.join(sorted(FIELDS - {'name'}))}: {c}")
        if c["name"] in seen:
            raise Refused(f"'{c['name']}' stands twice. Give two persons of one name different names, such as 'გიორგი (მამა)', and put the shared form under forms")
        seen.add(c["name"])
    types = [r[0] for r in conn.execute("SELECT code FROM vocabulary_term WHERE scheme='relation' ORDER BY id")]
    for r in sheet.get("relations") or []:
        if unknown := set(r) - RELATION:
            raise Refused(f"A relation has unknown fields: {', '.join(sorted(unknown))}")
        for k in ("from", "to"):
            if r.get(k) not in seen:
                raise Refused(f"'{r.get(k)}' is not among the characters")
        if r.get("type") not in types:
            raise Refused(f"'{r.get('type')}' is not a kind of relation. Kinds: {', '.join(types)}")
        if not r.get("passage") and r.get("start") is None:
            raise Refused(f"The relation {r['from']} - {r['to']} has no passage. Quote the words that state it")
        if r.get("certainty", "probable") not in ("certain", "probable", "possible", "disputed"):
            raise Refused("certainty is certain, probable, possible or disputed")


def _forms(c) -> list[str]:
    bare = c["name"].split(" (")[0]
    return list(dict.fromkeys([bare, *(c.get("forms") or []), *(c.get("titles") or [])]))


def add(conn, document: int, sheet: dict, *, by: str) -> dict:
    _check(conn, sheet)
    tz, rid, *_ = find_tokenization(conn, document)
    t = load(conn, tz)
    work = conn.execute("SELECT x.work_id FROM document d JOIN witness w ON w.id=d.witness_id JOIN expression x ON x.id=w.expression_id WHERE d.id=%s", (document,)).fetchone()[0]
    body = conn.execute("SELECT body FROM representation WHERE id=%s", (rid,)).fetchone()[0]
    for r in sheet.get("relations") or []:             # find every passage before anything is written
        locate(body, {"from": r.get("passage"), **{k: r[k] for k in ("nth", "start", "end") if k in r}})
    with recorded(conn, MENTIONS, f"Register of document {document}", by=by, parameters={"register": sheet}, inputs=[rid]) as run:
        ids = {}
        for c in sheet["characters"]:
            text = "; ".join(x for x in (c.get("role"), c.get("description")) if x) or None
            ids[c["name"]] = conn.execute("INSERT INTO entity (kind, work_id, preferred_label, description) VALUES (%s,%s,%s,%s) ON CONFLICT (work_id, kind, preferred_label) DO UPDATE SET description=coalesce(excluded.description, entity.description) RETURNING id",
                                          (c.get("kind") or "character", work, c["name"], text)).fetchone()[0]
            for f in _forms(c):
                conn.execute("INSERT INTO entity_alias (entity_id, alias, kind) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (ids[c["name"]], f, "title" if f in (c.get("titles") or []) else "name"))
        found = names.mentions([w.form for w in t.words], {c["name"]: _forms(c) for c in sheet["characters"]})
        titles = {f for c in sheet["characters"] for f in c.get("titles") or []}
        with conn.cursor() as c, c.copy("COPY mention (entity_id, representation_id, start_pos, end_pos, kind, origin, run_id, form, form_case, candidates) FROM STDIN") as copy:
            for m in found:
                one = len(m.names) == 1
                copy.write_row((ids[m.names[0]] if one else None, rid, t.words[m.first].start, t.words[m.last].end, "title" if m.form in titles else "name", "B_measurement", run.id, m.form, m.case, None if one else list(m.names)))
        clear, open_ = Counter(m.names[0] for m in found if len(m.names) == 1), Counter(m.form for m in found if len(m.names) > 1)
        missing = [c["name"] for c in sheet["characters"] if not clear[c["name"]]]
        run.notes.update(mentions=dict(clear), open_mentions=dict(open_), never_found=missing)
        if not sheet.get("ai"):
            new = _relations(conn, document, sheet, ids, run.id, "F_human_annotation")
    if sheet.get("ai"):
        with claims.model_run(conn, sheet["ai"], by=by, inputs=[rid], question=f"Relations in document {document}") as proposal:
            new = _relations(conn, document, sheet, ids, proposal.id, "E_llm_interpretation")
    return {"run_id": run.id, "mentions": dict(clear), "open_mentions": dict(open_), "never_found": missing, "new_relations": new}


def _relations(conn, document, sheet, ids, run_id, origin) -> int:
    new = 0
    for r in sheet.get("relations") or []:
        a, b = ids[r["from"]], ids[r["to"]]
        ev = claims.passage(conn, document, {"from": r.get("passage"), **{k: r[k] for k in ("nth", "start", "end") if k in r}})
        if conn.execute("""SELECT 1 FROM entity_relation x JOIN vocabulary_term v ON v.id=x.relation_type_id JOIN relation_evidence y ON y.relation_id=x.id JOIN evidence e ON e.id=y.evidence_id JOIN evidence n ON n.id=%s
                WHERE x.from_id=%s AND x.to_id=%s AND v.code=%s AND e.representation_id=n.representation_id AND e.start_pos=n.start_pos AND e.end_pos=n.end_pos""", (ev, a, b, r["type"])).fetchone():
            conn.execute("DELETE FROM evidence WHERE id=%s", (ev,))
            continue
        rel = conn.execute("INSERT INTO entity_relation (from_id, to_id, relation_type_id, origin, run_id, detail, certainty, during, note) SELECT %s, %s, id, %s, %s, %s, %s, %s, %s FROM vocabulary_term WHERE scheme='relation' AND code=%s RETURNING id",
                           (a, b, origin, run_id, r.get("detail"), r.get("certainty", "probable"), r.get("during"), r.get("note"), r["type"])).fetchone()[0]
        conn.execute("INSERT INTO relation_evidence (relation_id, evidence_id) VALUES (%s,%s)", (rel, ev))
        new += 1
    return new


def relations(conn, document: int) -> list[dict]:
    out: dict[int, dict] = {}
    for i, a, b, code, ka, detail, cert, during, note, origin, status, s, e, q, full, n in conn.execute("""SELECT x.id, f.preferred_label, t.preferred_label, v.code, v.label_ka, x.detail, x.certainty, x.during, x.note, x.origin::text, x.status::text, e.start_pos, e.end_pos, e.quote, g.may_show_full, g.snippet_chars
            FROM entity_relation x JOIN entity f ON f.id=x.from_id JOIN entity t ON t.id=x.to_id JOIN vocabulary_term v ON v.id=x.relation_type_id JOIN relation_evidence y ON y.relation_id=x.id JOIN evidence e ON e.id=y.evidence_id
            JOIN representation r ON r.id=e.representation_id JOIN document_version dv ON dv.id=r.document_version_id JOIN document d ON d.id=dv.document_id JOIN rights_record g ON g.id=d.rights_id WHERE d.id=%s ORDER BY x.id, e.start_pos""", (document,)):
        out.setdefault(i, {"id": i, "from": a, "to": b, "type": code, "type_ka": ka, "detail": detail, "certainty": cert, "during": during, "note": note, "origin": origin, "status": status, "passages": []})["passages"].append({"place": [s, e], "quote": claims.shown(q, full, n)})
    return list(out.values())


def review(conn, relation_id: int, decision: str, *, by: str, note=None):
    if decision not in ("confirmed", "rejected", "revised"):
        raise Refused("The decision is confirmed, rejected or revised")
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    if conn.execute("SELECT 1 FROM entity_relation WHERE id=%s", (relation_id,)).fetchone() is None:
        raise Refused(f"There is no relation {relation_id}")
    try:
        with conn.transaction():
            conn.execute("INSERT INTO relation_review (relation_id, reviewer_id, decision, note) VALUES (%s,%s,%s,%s)", (relation_id, agent(conn, by), decision, note))
            conn.execute("UPDATE entity_relation SET status=%s WHERE id=%s", (decision, relation_id))
        conn.commit()
    except psycopg.errors.RaiseException as e:
        raise Refused(e.diag.message_primary) from e


def template(conn, document: int, run_id: int | None = None) -> str:
    """A register to fill in, from the newest list of candidates if there is one."""
    find_tokenization(conn, document)
    row = conn.execute("SELECT x.payload FROM run_result x JOIN run_result f ON f.run_id=x.run_id AND f.kind='facts' JOIN analysis_run r ON r.id=x.run_id JOIN method m ON m.id=r.method_id WHERE m.code='names' AND r.status='succeeded' AND x.kind='candidates'"
                       " AND (f.payload->>'document')::bigint=%(d)s AND (%(r)s::bigint IS NULL OR r.id=%(r)s) ORDER BY r.id DESC LIMIT 1", {"d": document, "r": run_id}).fetchone()
    types = [f"{c} ({k})" for c, k in conn.execute("SELECT code, label_ka FROM vocabulary_term WHERE scheme='relation' ORDER BY id")]
    out = [f"# Register of document {document}. Delete what is not a character. Put all names of one person under one entry.", "# titles: words such as მეფე. If two persons share one, name it for both: it then stays open."]
    if row is None:
        out += ["# No candidates yet. Try: gtrdh analyse names --documents " + str(document), "characters:", "  - name: ''", "    forms: []", "    titles: []"]
    else:
        out.append("characters:")
        for r in (dict(zip(row[0]["columns"], x)) for x in row[0]["rows"]):
            out += [f"  - name: {r['name']}   # {r['count']} places, {r['acting']} in the ergative" + (f"; {r['hint']}" if r["hint"] else ""), "    forms: []"]
    return "\n".join([*out, "# Kinds of relations: " + ", ".join(types), "relations: []", "#  - {from: '', to: '', type: family, detail: '', passage: 'words of the text', certainty: probable, during: ''}"]) + "\n"
