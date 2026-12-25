"""Readings checked by a person: take a table out, correct it, bring it back.

The draft stays. The checked table becomes a new set of readings, and every change is kept with its author.
"""
import csv
import io

from psycopg.types.json import Jsonb

from .preprocess import find_tokenization
from .runs import Method, Refused, agent, recorded

CHECK = Method("checked-readings", "1", "Readings checked by a person", "tested", "Which reading does a person give to the word?", "lemma, part of speech, features", "one decision holds for all places with the same form and draft reading unless a place is named",
               "the draft suggests its answer to the person", "words the person did not look at keep their draft reading and are counted as unchecked")
COLUMNS = ("form", "place", "count", "lemma", "upos", "feats", "basis", "alternatives", "decision", "reason")


def _set(conn, document):
    tz, rid, _, _, stage = find_tokenization(conn, document)
    row = conn.execute("SELECT id, scheme, lemma_convention FROM annotation_set WHERE tokenization_id=%s ORDER BY is_draft, checked DESC, id DESC LIMIT 1", (tz,)).fetchone()
    if row is None:
        raise Refused(f"Document {document} has no readings. Run: gtrdh annotate {document}")
    return tz, rid, stage, *row


def _feats(f):
    return "|".join(f"{k}={v}" for k, v in sorted((f or {}).items()))


def _rows(conn, aset):
    return conn.execute("""SELECT t.id, t.form, t.start_pos, l.lemma, a.upos, a.feats, a.basis, (SELECT count(*) FROM token_analysis x WHERE x.annotation_set_id=a.annotation_set_id AND x.token_id=t.id AND x.part=1)
        FROM token_analysis a JOIN token t ON t.id=a.token_id LEFT JOIN lemma l ON l.id=a.lemma_id WHERE a.annotation_set_id=%s AND a.part=1 AND a.alternative=1 ORDER BY t.ord""", (aset,)).fetchall()


def queue(conn, document: int, *, checked=False, each_place=False) -> str:
    """Tab-separated table, frequent and doubtful words first."""
    *_, aset, _, _ = _set(conn, document)
    groups: dict[tuple, list] = {}
    for _, form, start, lemma, upos, feats, basis, alt in _rows(conn, aset):
        if checked or basis != "person":
            g = groups.setdefault((form, lemma, upos, _feats(feats), basis, start if each_place else None), [0, start, alt])
            g[0] += 1
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t", lineterminator="\n")
    w.writerow(COLUMNS)
    for (form, lemma, upos, feats, basis, place), (n, _, alt) in sorted(groups.items(), key=lambda x: (-x[1][0], x[0][4] != "guessed", x[1][1])):
        w.writerow([form, "" if place is None else place, n, lemma, upos, feats, basis, alt, "", ""])
    return out.getvalue()


def apply(conn, document: int, path, *, by: str) -> dict:
    tz, rid, stage, base, scheme, convention = _set(conn, document)
    with open(path, encoding="utf-8-sig", newline="") as f:
        table = [r for r in csv.DictReader(f, delimiter="\t") if (r.get("decision") or "").strip()]
    wrong = {r["decision"] for r in table} - {"ok", "changed"}
    if wrong or not table:
        raise Refused(f"Write ok or changed in the column 'decision'{', not ' + ', '.join(sorted(wrong)) if wrong else ': no row is decided'}")
    exact, general = {}, {}
    for r in table:
        if not r["lemma"] or not r["upos"]:
            raise Refused(f"'{r['form']}' has a decision but no lemma or part of speech")
        try:
            feats = dict(x.split("=", 1) for x in r["feats"].split("|") if x)
        except ValueError as e:
            raise Refused(f"Write the features of '{r['form']}' as Case=Nom|Number=Sing") from e
        (exact if r["place"] else general).setdefault((r["form"], int(r["place"])) if r["place"] else r["form"], []).append((r["decision"], r["lemma"], r["upos"], feats, r.get("reason") or None))
    if twice := [k for d in (exact, general) for k, v in d.items() if len(v) > 1 and any(x[0] == "changed" for x in v)]:
        raise Refused(f"'{twice[0] if isinstance(twice[0], str) else twice[0][0]}' has several decisions. Take the table out with --each-place and decide place by place")
    count = {"words_changed": 0, "words_confirmed": 0, "words_unchecked": 0}
    with recorded(conn, CHECK, f"Readings of document {document} checked by {by}", by=by, parameters={"base_set": base}, inputs=[rid]) as run:
        who = agent(conn, by)
        decided, changes = {}, []
        for tid, form, start, lemma, upos, feats, basis, _ in _rows(conn, base):
            options = exact.get((form, start)) or general.get(form)
            d = next((x for x in options if (x[1], x[2], x[3]) == (lemma, upos, feats or {})), options[0] if options[0][0] == "changed" else None) if options else None
            if d is None:
                count["words_unchecked"] += basis != "person"
                count["words_confirmed"] += basis == "person"
                continue
            changed = (d[1], d[2], d[3]) != (lemma, upos, feats or {})
            count["words_changed" if changed else "words_confirmed"] += 1
            decided[tid] = d
            if changed:
                changes.append((tid, {"lemma": lemma, "upos": upos, "feats": feats, "basis": basis}, {"lemma": d[1], "upos": d[2], "feats": d[3]}, d[4]))
        count["words_unchecked"] += conn.execute("SELECT count(*) FROM token t WHERE t.tokenization_id=%s AND t.kind='word' AND NOT EXISTS (SELECT 1 FROM token_analysis a WHERE a.annotation_set_id=%s AND a.token_id=t.id)", (tz, base)).fetchone()[0]
        aset = conn.execute("INSERT INTO annotation_set (representation_id, tokenization_id, scheme, scheme_version, lemma_convention, origin, run_id, annotator_id, is_draft, checked) VALUES (%s,%s,%s,'2',%s,%s,%s,%s,%s,true) RETURNING id",
                            (rid, tz, scheme, convention, "F_human_annotation" if not count["words_unchecked"] else "D_ml_prediction", run.id, who, count["words_unchecked"] > 0)).fetchone()[0]
        ids = list(decided)
        conn.execute("""INSERT INTO token_analysis (annotation_set_id, token_id, part, part_form, alternative, lemma_id, upos, xpos, feats, score, basis) SELECT %s, token_id, part, part_form, alternative, lemma_id, upos, xpos, feats, score, basis
            FROM token_analysis WHERE annotation_set_id=%s AND NOT (token_id=ANY(%s) AND part=1)""", (aset, base, ids))
        with conn.cursor() as c:
            c.executemany("INSERT INTO lemma (lemma, convention, stage, upos) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", list({(d[1], convention, stage, d[2]) for d in decided.values()}))
            lemma_id = {(l, u): i for i, l, u in conn.execute("SELECT id, lemma, upos FROM lemma WHERE convention=%s AND stage=%s", (convention, stage))}
            c.executemany("INSERT INTO token_analysis (annotation_set_id, token_id, part, alternative, lemma_id, upos, feats, basis) VALUES (%s,%s,1,1,%s,%s,%s,'person')", [(aset, t, lemma_id[d[1], d[2]], d[2], Jsonb(d[3]) if d[3] else None) for t, d in decided.items()])
            c.executemany("INSERT INTO human_correction (target_table, target_id, before, after, reason, corrected_by) VALUES ('token',%s,%s,%s,%s,%s)", [(t, Jsonb(b), Jsonb(a), why, who) for t, b, a, why in changes])
        run.notes.update(count, annotation_set=aset)
    return {"run_id": run.id, "annotation_set_id": aset, **count}
