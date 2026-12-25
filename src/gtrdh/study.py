"""Phase 7 on stored texts: corpora, analyses as recorded runs, repeats, concordance.

An analysis is a function of texts, parameters and a seed. It never reads the database by itself, so the same input gives the same result.
"""
import csv
import json
import math
import re
from collections import Counter

import numpy as np
import psycopg
from psycopg.types.json import Jsonb

from .analysis import lexical as lx
from .analysis import stats
from .analysis import stylometry as st
from .analysis import verse
from .characters import analyses as characters
from .editing import analyses as editing
from .editing import witnesses
from .narrative import analyses as narrative
from .narrative import units
from .preprocess import find_tokenization
from .preprocessing import normalize, profiles
from .runs import Refused, recorded
from .themes import analyses as themes
from .themes import lists
from .texts import Analysis, Output, Text, Word
from .texts import method as _m

BRACKETS = str.maketrans("", "", "()[]{}<>⟨⟩")
PACKAGES = ("numpy", "scipy", "networkx", "scikit-learn", "psycopg")
SHORTEST_TEXT = 1000                   # words; shorter texts were dropped in a study of medieval hagiography (Camps, Clérice and Pinche 2020)
SHORT_VERSE_OR_OLD = 5000              # words; below this two stretches of one book of verse or old prose were often not nearest to each other (validation/results/unseen-authors.csv)


# ---------- corpora ----------

def corpus_create(conn, name: str, *, purpose: str, sampling_frame: str) -> int:
    try:
        cid = conn.execute("INSERT INTO corpus (name, purpose, sampling_frame) VALUES (%s,%s,%s) RETURNING id", (name, purpose, sampling_frame)).fetchone()[0]
    except psycopg.errors.UniqueViolation as e:
        conn.rollback()
        raise Refused(f"There is already a corpus '{name}'") from e
    vid = conn.execute("INSERT INTO corpus_version (corpus_id, version) VALUES (%s,'1') RETURNING id", (cid,)).fetchone()[0]
    conn.commit()
    return vid


def corpus_version(conn, name: str, version: str | None = None):
    row = conn.execute("SELECT v.id, v.version, v.frozen_at FROM corpus_version v JOIN corpus c ON c.id=v.corpus_id WHERE c.name=%s AND (%s::text IS NULL OR v.version=%s) ORDER BY v.id DESC LIMIT 1", (name, version, version)).fetchone()
    if row is None:
        raise Refused(f"There is no corpus '{name}'" + (f" with version {version}" if version else ""))
    return row


def corpus_add(conn, name: str, document: int, *, role: str, labels: dict, layer=None, variant=None):
    """Add a text with the word division it has now. Labels, such as author, genre or work, are what later comparisons group by."""
    vid, version, frozen = corpus_version(conn, name)
    if frozen:
        raise Refused(f"Version {version} of '{name}' is frozen. Open a new one: gtrdh corpus new-version {name}")
    tz, rid, *_ = find_tokenization(conn, document, layer, variant)
    with conn.transaction():
        conn.execute("INSERT INTO corpus_member (corpus_version_id, representation_id, role, stratum, tokenization_id) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (corpus_version_id, representation_id)"
                     " DO UPDATE SET role=excluded.role, stratum=excluded.stratum, tokenization_id=excluded.tokenization_id", (vid, rid, role, Jsonb(labels), tz))
    conn.commit()


def corpus_new_version(conn, name: str) -> str:
    vid, version, frozen = corpus_version(conn, name)
    if not frozen:
        raise Refused(f"Version {version} of '{name}' is still open")
    new = conn.execute("INSERT INTO corpus_version (corpus_id, version) SELECT corpus_id, (SELECT count(*)+1 FROM corpus_version x WHERE x.corpus_id=v.corpus_id)::text FROM corpus_version v WHERE id=%s RETURNING id, version", (vid,)).fetchone()
    conn.execute("INSERT INTO corpus_member (corpus_version_id, representation_id, role, stratum, tokenization_id) SELECT %s, representation_id, role, stratum, tokenization_id FROM corpus_member WHERE corpus_version_id=%s", (new[0], vid))
    conn.commit()
    return new[1]


def corpus_members(conn, vid: int) -> list[dict]:
    rows = conn.execute("""SELECT d.id, d.title, m.role::text, m.stratum, m.tokenization_id, r.layer::text, r.variant, (SELECT count(*) FROM token t WHERE t.tokenization_id=m.tokenization_id AND t.kind='word')
        FROM corpus_member m JOIN representation r ON r.id=m.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id WHERE m.corpus_version_id=%s ORDER BY d.id, r.id""", (vid,)).fetchall()
    return [dict(zip(("document", "title", "role", "labels", "tokenization", "layer", "variant", "words"), r)) for r in rows]


def corpus_freeze(conn, name: str):
    vid, version, frozen = corpus_version(conn, name)
    if frozen:
        raise Refused(f"Version {version} of '{name}' is already frozen")
    members = corpus_members(conn, vid)
    if not members:
        raise Refused("An empty corpus cannot be frozen")
    sheet = {"texts": len(members), "words": sum(m["words"] for m in members), "layers": sorted({m["layer"] for m in members}),
             "labels": {k: dict(Counter(str((m["labels"] or {}).get(k)) for m in members)) for k in sorted({k for m in members for k in m["labels"] or {}})}}
    conn.execute("UPDATE corpus_version SET datasheet=%s, frozen_at=now() WHERE id=%s", (Jsonb(sheet), vid))
    conn.commit()
    return sheet


# ---------- reading texts ----------

def load(conn, tokenization: int, *, labels=None, role=None, lemmas="no", annotation=None, division=0) -> Text:
    """lemmas: no, needed, or if-any. annotation: a given set of analyses; otherwise a checked set if there is one, else the newest draft. division: one part of the text only."""
    rid, stage, doc, title, layer, variant, full, snippet = conn.execute("""SELECT z.representation_id, z.stage, d.id, d.title, r.layer::text, r.variant, x.may_show_full, x.snippet_chars FROM tokenization z
        JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id JOIN rights_record x ON x.id=d.rights_id WHERE z.id=%s""", (tokenization,)).fetchone()
    reading, draft, aset = {}, False, None
    if lemmas != "no":
        row = conn.execute("SELECT id, is_draft FROM annotation_set WHERE tokenization_id=%s AND (%s::bigint IS NULL OR id=%s) ORDER BY is_draft, checked DESC, id DESC LIMIT 1", (tokenization, annotation, annotation)).fetchone()
        if row is None and lemmas == "needed":
            raise Refused(f"Document {doc} has no lemmas. Run: gtrdh annotate {doc}")
        if row:
            aset, draft = row
            # A written word with two parts counts under its first part, as the others are clitics and particles.
            reading = {t: (l, (u, f, b), n) for t, l, u, f, b, n in conn.execute("SELECT a.token_id, l.lemma, a.upos, a.feats, a.basis, (SELECT count(*) FROM token_analysis x WHERE x.annotation_set_id=a.annotation_set_id AND x.token_id=a.token_id AND x.part=1) FROM token_analysis a LEFT JOIN lemma l ON l.id=a.lemma_id WHERE a.annotation_set_id=%s AND a.part=1 AND a.alternative=1", (aset,))}
    words, marks = [], Counter()
    order: dict[int, int] = {}
    parts = [r[0] for r in conn.execute("SELECT DISTINCT g.start_pos FROM segment g JOIN segment_set s ON s.id=g.segment_set_id WHERE g.representation_id=%s AND s.origin='A_source' AND g.kind='division' ORDER BY 1", (rid,))]
    if division and not 1 <= division <= len(parts):
        raise Refused(f"Document {doc} has {len(parts)} divisions")
    low, high = (parts[division - 1], parts[division] if division < len(parts) else float("inf")) if division else (0, float("inf"))
    for tid, form, kind, s, e, sid in conn.execute("SELECT id, form, kind, start_pos, end_pos, sentence_id FROM token WHERE tokenization_id=%s ORDER BY ord", (tokenization,)):
        k = order.setdefault(sid, len(order))
        if not low <= s < high:
            continue
        if kind == "word":
            words.append(Word(form.translate(BRACKETS), s, e, k, *reading.get(tid, (None, None, 0))))
        elif kind == "punctuation":
            marks[form] += 1
    return Text(doc, rid, tokenization, title, stage, f"{layer}/{variant}", labels or {}, role, words, len(order), marks, [] if division else parts, full, snippet, draft,
                sum(w.lemma is None for w in words) if lemmas == "needed" else 0, aset)


def _prepare(conn, texts, needs, p):
    """What only some analyses read: the text itself, the register of characters, marks made by people. The settings then name the exact versions."""
    if "one" in needs and len(texts) != 1:
        raise Refused("This analysis takes one text at a time")
    if "body" in needs:
        for t in texts:
            t.body = conn.execute("SELECT body FROM representation WHERE id=%s", (t.representation,)).fetchone()[0]
    if "witnesses" in needs:
        if len({t.document for t in texts}) < max(2, len(texts)):
            raise Refused("Name two or more different texts that are witnesses of one work")
        sign = witnesses.signs(conn, [t.document for t in texts])
        for t in texts:                                # a repeated run keeps the signs of its first time
            t.labels.setdefault("siglum", sign.get(t.document) or f"D{t.document}")
            if t.document not in sign:
                t.labels["unregistered"] = True
        if len({t.labels["siglum"] for t in texts}) < len(texts):
            raise Refused("Two of these texts have the same sign: they belong to different works")
    if "list" in needs:
        sheet = lists.get(conn, p["list"])
        p["list"] = sheet["number"]
        for t in texts:
            t.wordlist = sheet["entries"]
    if "cast" in needs or p.get("characters"):
        if len(texts) != 1:
            raise Refused("A register of characters belongs to one text: name one document")
        row = conn.execute("SELECT r.id FROM analysis_run r JOIN method m ON m.id=r.method_id JOIN run_input i ON i.run_id=r.id WHERE m.code='mentions' AND r.status='succeeded' AND i.representation_id=%s AND (%s=0 OR r.id=%s) ORDER BY r.id DESC LIMIT 1", (texts[0].representation, p["cast"], p["cast"])).fetchone()
        if row is None:
            raise Refused(f"There is no such register of characters for document {texts[0].document}. Begin with: gtrdh cast template {texts[0].document}")
        p["cast"] = row[0]
        texts[0].mentions = [dict(zip(("start", "end", "person", "candidates", "case", "form"), r)) for r in conn.execute("SELECT m.start_pos, m.end_pos, e.preferred_label, m.candidates, m.form_case, m.form FROM mention m LEFT JOIN entity e ON e.id=m.entity_id WHERE m.run_id=%s ORDER BY m.start_pos", (row[0],))]
    wanted = [int(x) for x in re.findall(r"set:(\d+)", str(p.get("units", "")) + "," + str(p.get("together", "")))] + [int(x) for x in re.findall(r"\d+", str(p.get("marks", "")))]
    for i in wanted:
        texts[0].sets[i] = units.show(conn, i)
        if texts[0].sets[i]["representation"] != texts[0].representation:
            raise Refused(f"The set {i} belongs to another text or layer")


def _targets(conn, documents, corpus, version):
    """(rows of (tokenization, labels, role), frozen corpus version or None)"""
    if (documents is None) == (corpus is None):
        raise Refused("Give either documents or a corpus")
    if documents is not None:
        return [(find_tokenization(conn, d)[0], {}, None) for d in documents], None
    vid, v, frozen = corpus_version(conn, corpus, version)
    if not frozen:
        raise Refused(f"Version {v} of '{corpus}' can still change. First: gtrdh corpus freeze {corpus}")
    return [(m["tokenization"], m["labels"] or {}, m["role"]) for m in corpus_members(conn, vid)], vid


# ---------- running and repeating ----------

def analyse(conn, code: str, *, by: str, documents=None, corpus=None, version=None, disputed=None, params=None, seed=20261225, _repeat=None) -> Output:
    a = ANALYSES[code]
    unknown = set(params or {}) - set(a.defaults)
    if unknown:
        raise Refused(f"Unknown setting: {', '.join(sorted(unknown))}. Known: {', '.join(a.defaults)}")
    p = {**a.defaults, **(params or {})}
    for k, v in p.items():                             # settings from the command line are text
        kind = type(a.defaults[k])
        try:
            p[k] = v if isinstance(v, kind) and not (kind is int and isinstance(v, bool)) else {"true": True, "false": False}[str(v).lower()] if kind is bool else kind(v)
        except (ValueError, KeyError) as e:
            raise Refused(f"{k} must be {'true or false' if kind is bool else 'a number'}, not '{v}'") from e
    if _repeat:
        targets, vid, repeats = _repeat
    else:
        targets, vid = _targets(conn, documents, corpus, version)
        repeats = None
        if code == "names" and corpus is not None:
            if disputed is None:
                raise Refused("Name the text whose names you look for: --disputed ID. The corpus only shows which words are common elsewhere")
            targets = [t for t in targets if t[0] != find_tokenization(conn, disputed)[0]]
        if disputed is not None and code not in ("authorship", "rolling", "names"):
            raise Refused(f"'{code}' does not take a disputed text")
        if disputed is not None:
            tz = find_tokenization(conn, disputed)[0]
            if any(conn.execute("SELECT r.document_version_id FROM tokenization z JOIN representation r ON r.id=z.representation_id WHERE z.id=%s", (t,)).fetchone()
                   == conn.execute("SELECT r.document_version_id FROM tokenization z JOIN representation r ON r.id=z.representation_id WHERE z.id=%s", (tz,)).fetchone() for t, *_ in targets):
                raise Refused("The disputed text is part of the comparison corpus")
            targets = targets + [(tz, {}, "disputed")]
        targets = [(*t, None) for t in targets]
    lemmas = "needed" if p.get("unit") == "lemma" or "lemmas" in a.needs else "if-any" if code == "word" else "no"
    texts = [load(conn, t, labels=l, role=r, lemmas=lemmas, annotation=s, division=p.get("division", 0)) for t, l, r, s in targets]
    if not any(t.words for t in texts):
        raise Refused("There are no words to count")
    _prepare(conn, texts, a.needs, p)
    with recorded(conn, a.method, f"{a.method.question} Texts: {len(texts)}", by=by, parameters={"settings": p, "targets": [[t.tokenization, t.labels, t.role, t.annotation] for t in texts]}, inputs=[t.representation for t in texts],
                  corpus_version=vid, seed=seed, repeats=repeats, packages=PACKAGES) as run:
        out: Output = a.run(texts, p, seed)
        if len({t.layer.split("/")[0] for t in texts}) > 1:
            out.warnings.append("The texts are not on the same layer: " + ", ".join(sorted({t.layer for t in texts})) + ". Differences may come from editing")
        if any(t.draft for t in texts) and (lemmas == "needed" or out.facts.get("readings")):
            out.warnings.append("Lemmas come from a draft analysis that no person has checked")
        if n := sum(t.unread for t in texts):
            out.warnings.append(f"{n} words have no lemma and are left out")
        for name, rows in out.tables.items():
            columns = list(dict.fromkeys(k for r in rows for k in r))
            run.result(name, payload={"columns": columns, "rows": [[r.get(k) for k in columns] for r in rows]})      # JSON objects do not keep the order of their keys
        run.result("facts", origin=a.facts_origin, payload=out.facts)
        run.warnings += out.warnings
    out.run_id = run.id
    return out


def _results(conn, run_id):
    return {k: p if k == "facts" else [dict(zip(p["columns"], r)) for r in p["rows"]] for k, p in conn.execute("SELECT kind, payload FROM run_result WHERE run_id=%s ORDER BY id", (run_id,))}


def alike(a, b) -> bool:
    """The same results, where measured numbers may differ by rounding: another processor or number of threads adds up in another order."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(alike(v, b[k]) for k, v in a.items())
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(alike, a, b))
    if type(a) in (int, float) and type(b) in (int, float) and float in (type(a), type(b)):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    return type(a) is type(b) and a == b


def repeat(conn, run_id: int, *, by: str) -> Output:
    """Run an analysis again on the same word divisions, settings and seed, and compare every number up to rounding."""
    row = conn.execute("SELECT m.code, m.version, r.parameters, r.random_seed, r.corpus_version_id, r.status FROM analysis_run r JOIN method m ON m.id=r.method_id WHERE r.id=%s", (run_id,)).fetchone()
    if row is None or row[0] not in ANALYSES or row[5] != "succeeded":
        raise Refused(f"Run {run_id} is not a finished analysis")
    code, ver, p, seed, vid, _ = row
    if ver != ANALYSES[code].method.version:
        raise Refused(f"Run {run_id} used version {ver} of the method; this program has {ANALYSES[code].method.version}")
    out = analyse(conn, code, by=by, params=p["settings"], seed=seed, _repeat=([tuple(t) for t in p["targets"]], vid, run_id))
    out.same = alike(_results(conn, run_id), _results(conn, out.run_id))
    return out


def show_run(conn, run_id: int) -> dict:
    row = conn.execute("""SELECT m.code, m.version, m.maturity, m.card, r.question, r.status, r.error, r.parameters, r.environment, r.random_seed, r.repeats_run_id, a.preferred_name, r.started_at, r.finished_at
        FROM analysis_run r JOIN method m ON m.id=r.method_id LEFT JOIN agent a ON a.id=r.started_by WHERE r.id=%s""", (run_id,)).fetchone()
    if row is None:
        raise Refused(f"There is no run {run_id}")
    d = dict(zip(("method", "method_version", "maturity", "card", "question", "status", "error", "parameters", "environment", "seed", "repeats", "by", "started", "finished"), row))
    return {"run": run_id, **d, "results": _results(conn, run_id)}


def closed_documents(conn, run_id: int) -> list[int]:
    """Texts of a run whose rights record keeps derived data here."""
    return [r[0] for r in conn.execute("""SELECT DISTINCT d.id FROM run_input i JOIN representation r ON r.id=i.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id
        JOIN rights_record x ON x.id=d.rights_id WHERE i.run_id=%s AND NOT x.may_export_derived ORDER BY 1""", (run_id,))]


def export_csv(conn, run_id: int, path):
    """Write the first table of a run. Counts taken from a text may leave only if its rights record says so."""
    closed = closed_documents(conn, run_id)
    if closed:
        raise Refused(f"The rights record does not allow the export of derived data for document(s) {', '.join(map(str, closed))}")
    rows = next((p for k, p in _results(conn, run_id).items() if k != "facts" and p), None)
    if rows is None:
        raise Refused(f"Run {run_id} has no table")
    with open(path, "x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in r.items()} for r in rows)


# ---------- concordance: passages, not measurements, so no run ----------

def _fold(any_spelling):
    if not any_spelling:
        return lambda s: s
    known: dict[str, str] = {}
    p = profiles.BUILT_IN["old-search"]

    def fold(s):
        if s not in known:
            known[s] = normalize.apply(s, p).text
        return known[s]
    return fold


def _to_original(conn, representation, spans):
    """Positions in the diplomatic layer, through every derived layer in between."""
    while (row := conn.execute("SELECT layer::text, derived_from_id FROM representation WHERE id=%s", (representation,)).fetchone())[0] != "diplomatic":
        rows = [normalize.Alignment(*r) for r in conn.execute("SELECT start_pos, end_pos, parent_start, parent_end, coalesce(rule,'') FROM representation_alignment WHERE representation_id=%s ORDER BY ord", (representation,))]
        if not rows:
            return [None] * len(spans)
        m = normalize.PositionMap(rows)
        spans, representation = [m.to_parent(*s) for s in spans], row[1]
    return spans


def concordance(conn, query: str, *, documents=None, corpus=None, version=None, context=8, any_spelling=False, starts_with=False, lemma=False, division=0, limit=1000) -> dict:
    targets, _ = _targets(conn, documents, corpus, version)
    fold = _fold(any_spelling)
    wanted = fold(query.translate(BRACKETS))
    lines, total, hidden = [], 0, False
    for tz, labels, _ in targets:
        t = load(conn, tz, labels=labels, lemmas="needed" if lemma else "no", division=division)
        value = lambda w: fold((w.lemma or "") if lemma else w.form)
        hits = [i for i, w in enumerate(t.words) if (value(w).startswith(wanted) if starts_with else value(w) == wanted)]
        total += len(hits)
        hits = hits[:max(0, limit - len(lines))]
        if not hits:
            continue
        body = conn.execute("SELECT body FROM representation WHERE id=%s", (t.representation,)).fetchone()[0]
        original = _to_original(conn, t.representation, [(t.words[i].start, t.words[i].end) for i in hits])
        for i, place in zip(hits, original):
            w, a, b = t.words[i], max(0, i - context), min(len(t.words), i + context + 1)
            s, e = t.words[a].start, t.words[b - 1].end
            line = {"document": t.document, "title": t.title, "sentence": w.sentence + 1, "place": [w.start, w.end], "original_place": list(place) if place else None, "left": None, "match": None, "right": None}
            if not t.show_full:                        # the longest context the rights allow, cut at whole words
                while e - s > t.snippet and (a < i or b - 1 > i):
                    if b - 1 > i and (a == i or t.words[b - 1].end - w.end >= w.start - t.words[a].start):
                        b -= 1
                    else:
                        a += 1
                    s, e = t.words[a].start, t.words[b - 1].end
            if t.show_full or e - s <= t.snippet:
                line.update(left=body[s:w.start], match=body[w.start:w.end], right=body[w.end:e])
            else:
                hidden = True
            lines.append(line)
    return {"query": query, "total": total, "lines": lines, "note": "The rights record of some texts allows positions only, not passages" if hidden else ""}


# ---------- analyses ----------

def _parts(texts, unit):
    """What dispersion is measured over: the texts of a corpus, the divisions of one text, or ten equal parts."""
    if len(texts) > 1:
        return [t.series(unit) for t in texts], f"{len(texts)} texts"
    t = texts[0]
    if len(t.parts) > 1:
        out = [[] for _ in range(len(t.parts) + 1)]
        for w in t.words:
            if v := w.form if unit == "form" else w.lemma:
                out[int(np.searchsorted(t.parts, w.start, side="right"))].append(v)
        out = [p for p in out if p]
        return out, f"{len(out)} divisions of the text"
    s, k = t.series(unit), min(10, max(len(t.series(unit)), 1))
    return [s[len(s) * i // k:len(s) * (i + 1) // k] for i in range(k)], f"{k} equal parts of the text"


def _words(texts, p, seed) -> Output:
    parts, what = _parts(texts, p["unit"])
    counts, total = [Counter(x) for x in parts], Counter()
    for c in counts:
        total.update(c)
    sizes, n = [len(x) for x in parts], sum(map(len, parts))
    first, last = {}, {}
    for t in texts:
        for w in t.words:
            v = w.form if p["unit"] == "form" else w.lemma
            first.setdefault(v, (t.document, w.start))
            last[v] = (t.document, w.start)
    many = len(texts) > 1
    rows = []
    for w, c in sorted(total.items(), key=lambda x: (-x[1], x[0])):
        if c >= p["min_count"]:
            d = lx.dispersion([x[w] for x in counts], sizes)
            rows.append({"word": w, "count": c, "per_10k": lx.per_10k(c, n), "parts_with_it": d["range"], "dp": d["dp"], "dp_norm": d["dp_norm"],
                         "first": list(first[w]) if many else first[w][1], "last": list(last[w]) if many else last[w][1]})
    out = Output({"words": rows}, {"words": n, "different_words": len(total), "parts": what, "unit": p["unit"]})
    if many:
        out.tables["distinctive"] = [{"document": t.document, "title": t.title, "words": [{"word": w, "tf_idf": v} for w, v in sorted(s.items(), key=lambda x: (-x[1], x[0]))[:15] if v > 0]}
                                     for t, s in zip(texts, lx.tf_idf([x.series(p["unit"]) or [""] for x in texts]))]
    return out


def _word(texts, p, seed) -> Output:
    fold = _fold(p["any_spelling"])
    if not p["word"]:
        raise Refused("Say which word: --set word=...")
    wanted, rows, n, forms, readings = fold(p["word"]), [], 0, Counter(), Counter()
    for t in texts:
        hits = [w for w in t.words if fold(w.form if p["unit"] == "form" else w.lemma or "") == wanted]
        forms.update(w.form for w in hits)
        readings.update((w.lemma, w.reading[0], json.dumps(w.reading[1] or {}, ensure_ascii=False, sort_keys=True), w.reading[2], t.draft) for w in hits if w.reading)
        n += len(hits)
        rows.append({"document": t.document, "title": t.title, "period": t.stage, "count": len(hits), "words": len(t.words), "per_10k": lx.per_10k(len(hits), len(t.words)),
                     "first": hits[0].start if hits else None, "last": hits[-1].start if hits else None, "places": [w.start for w in hits]})
    parts, what = _parts(texts, p["unit"])
    d = lx.dispersion([sum(fold(w) == wanted for w in x) for x in parts], [len(x) for x in parts])
    out = Output({"by_text": rows}, {"word": p["word"], "count": n, "per_10k": lx.per_10k(n, sum(len(t.words) for t in texts)), "forms": dict(forms.most_common()),
                                     "readings": [{"lemma": l, "upos": u, "feats": json.loads(f), "basis": b, "draft": d, "count": c} for (l, u, f, b, d), c in readings.most_common()], "dispersion": d, "parts": what,
                                     "by_part": [sum(fold(w) == wanted for w in x) for x in parts]})
    if not n:
        out.warnings.append("The word does not occur here. In a small sample that means little")
    return out


def _lexis(texts, p, seed) -> Output:
    rows = []
    for t in texts:
        w, s = t.series(), t.by_sentence()
        marks = sum(t.marks.values())
        rows.append({"document": t.document, "title": t.title, **lx.diversity(w, p["window"]), "word_length": lx.lengths([len(x) for x in w]), "sentence_length": lx.lengths([len(x) for x in s]),
                     "punctuation_per_10k": lx.per_10k(marks, len(w)), "punctuation": {k: lx.per_10k(v, len(w)) for k, v in t.marks.most_common(12)},
                     "letters": {c: n for c, n in Counter("".join(w)).most_common()}})
    out = Output({"texts": rows}, {"window": p["window"]})
    if any(r["mattr"] is None for r in rows):
        out.warnings.append(f"Texts shorter than {p['window']} words have no moving average")
    if len(texts) > 1 and max(r["words"] for r in rows) > 1.2 * max(min(r["words"] for r in rows), 1):
        out.warnings.append("The texts differ in length: compare the moving average (mattr), not the plain type-token ratio or the share of hapax words")
    return out


def _phrases(texts, p, seed) -> Output:
    sents = [s for t in texts for s in t.by_sentence(p["unit"])]
    rows = lx.repeated_phrases(sents, p["shortest"], p["longest"], p["min_count"])
    limit = min((10 ** 9 if t.show_full else t.snippet) for t in texts)
    shown = [r for r in rows if len(r["phrase"]) <= limit]
    out = Output({"phrases": shown}, {"found": len(rows), "unit": p["unit"]})
    if len(shown) < len(rows):
        out.warnings.append(f"{len(rows) - len(shown)} phrases are longer than the rights record allows to show")
    return out


def _verse(texts, p, seed) -> Output:
    rows, lines, poem = [], Counter(), []
    for t in texts:
        for i, places in enumerate(verse.stanzas(t.body), 1):
            s = [t.body[a:b] for a, b in places]
            poem.append(s)
            count = [verse.halves(x)[0] for x in s]
            lines.update(count)
            ending, n = verse.rhyme(s)
            rows.append({"document": t.document, "number": i, "start": places[0][0], "end": places[-1][1], "syllables": count, "kind": verse.kind(s), "rhyme": ending, "rhyme_syllables": n})
    if not rows:
        raise Refused("No stanzas were found: the text has no blocks of two or more lines")
    kinds, rhymes = Counter(r["kind"] for r in rows), Counter(r["rhyme"] for r in rows if r["rhyme"])
    sixteen = lines[16] / lines.total()
    out = Output({"stanzas": rows,
                  "kinds": [{"kind": k, "stanzas": n, "share": n / len(rows), "rhyme_syllables": dict(sorted(Counter(r["rhyme_syllables"] for r in rows if r["kind"] == k).items()))} for k, n in kinds.most_common()],
                  "rhymes": [{"rhyme": k, "stanzas": n} for k, n in rhymes.most_common(200)]},
                 {"stanzas": len(rows), "lines": lines.total(), "share_of_16": sixteen, "different_rhymes": len(rhymes), **verse.agreement(poem, seed=seed)},
                 ["Syllables, word borders and letters are counted. Stress and feet inside a word are not written and not guessed"])
    if sixteen < 0.5:
        out.warnings.append("Most lines do not have 16 syllables, so high and low shairi say nothing here")
    return out


def _collocates(texts, p, seed) -> Output:
    if not p["word"]:
        raise Refused("Say which word: --set word=...")
    fold = _fold(p["any_spelling"])
    sents = [s for t in texts for s in t.by_sentence(p["unit"])]
    node = {w for s in sents for w in s if fold(w) == fold(p["word"])}
    rows = lx.collocates(sents, node, p["span"], p["min_count"])
    out = Output({"collocates": rows}, {"word": p["word"], "forms": sorted(node), "node_count": sum(w in node for s in sents for w in s), "span": p["span"], "words": sum(map(len, sents))})
    if out.facts["node_count"] < 20:
        out.warnings.append("The word occurs fewer than 20 times: read the passages instead of the scores")
    return out


def _keywords(texts, p, seed) -> Output:
    values = Counter(str(t.labels.get(p["label"])) for t in texts)
    if not p["target"] or p["target"] not in values or len(values) < 2:
        raise Refused(f"No text has {p['label']}={p['target']}, or all have. Values here: {', '.join(values)}")
    a, b = [t for t in texts if str(t.labels.get(p["label"])) == p["target"]], [t for t in texts if str(t.labels.get(p["label"])) != p["target"]]
    warnings, per = [], p["one_vote_per"]
    who = lambda t: t.labels.get("author") if not str(t.labels.get("author") or "უცნობი").startswith("უცნობი") else None
    known = [who(t) for t in texts if who(t)]
    shared = p["label"] != "author" and len(set(known)) < len(known)
    if per == "auto":
        per = "author" if shared else "no"
        if shared:
            warnings.append("Some authors have several texts. Together they have one vote, because one author's habits would look like a habit of the group")
    if per not in ("no", ""):                          # several texts of one author are one observation; an unknown author is not one person
        voter = lambda t: (who(t) if per == "author" else t.labels.get(per)) or ("text", t.document)
        merge = lambda g: list({k: [w for t in g if voter(t) == k for w in t.series(p["unit"])] for k in dict.fromkeys(map(voter, g))}.values())
        sa, sb = merge(a), merge(b)
    else:
        sa, sb = ([t.series(p["unit"]) for t in g] for g in (a, b))
        if shared:
            warnings.append("Some texts share an author, so they are not independent, and the test finds differences where there are none. Use --set one_vote_per=author")
        if p["label"] == "author":
            warnings.append("Texts of one author share themes: a key word may show a topic, not a habit")
    r = lx.keywords(sa, sb, segment=p["segment"], min_texts=p["min_texts"], permutations=p["permutations"], seed=seed)
    return Output({"keywords": r["words"][:p["limit"]]}, {"target": p["target"], "target_texts": len(sa), "comparison_texts": len(sb), "words_tested": r["tested"], "correction": "largest difference in every shuffle"}, warnings + r["warnings"])


def parse_features(s: str) -> list[tuple[str, int, int]]:
    out = []
    for x in s.split(","):
        m = re.fullmatch(r"(words|characters):(\d+):(\d+)", x.strip())
        if not m or not 1 <= int(m[2]) <= 10 or int(m[3]) < 2:
            raise Refused(f"Write features as words:1:300 or characters:3:1000 (kind, length of the sequence, how many), not '{x}'")
        out.append((m[1], int(m[2]), int(m[3])))
    return out


def _sampled(texts, size, seed):
    """One continuous stretch of the same length from each text, so that length does not decide."""
    if not size:
        return [t.series() for t in texts]
    rng = np.random.default_rng(seed)
    out = []
    for t in texts:
        w = t.series()
        if len(w) < size:
            raise Refused(f"Document {t.document} has fewer than {size} words")
        k = int(rng.integers(0, len(w) - size + 1))
        out.append(w[k:k + size])
    return out


def _metric(p):
    if p["distance"] not in st.METRICS:
        raise Refused(f"Unknown distance '{p['distance']}'. Use one of: {', '.join(st.METRICS)}")
    return p["distance"]


def _style(texts, p, seed) -> Output:
    if len(texts) < 3:
        raise Refused("At least three texts are needed: a distance means something only next to another one")
    metric, (kind, n, size) = _metric(p), parse_features(p["features"])[0]
    series = _sampled(texts, p["sample"], seed)
    counts = [st.features(w, kind, n) for w in series]
    table = st.Table.build(counts, size, culling=p["culling"])
    d = st.distances(table.values, metric)
    link = st.cluster(d, p["linkage"])
    names = [f"{t.document} {t.title}" for t in texts]
    pca = st.principal_components(table.values)
    lengths = sorted({max(10, len(table.features) * k // 5) for k in range(1, 6)})
    out = Output({"distances": [{"a": texts[i].document, "b": texts[j].document, "distance": float(d[i, j])} for i in range(len(texts)) for j in range(i)],
                  "texts": [{"document": t.document, "title": t.title, "words": len(w), "labels": t.labels, "x": s[0], "y": s[1] if len(s) > 1 else 0.0} for t, w, s in zip(texts, series, pca["scores"])],
                  "stable_groups": [{"documents": [texts[i].document for i in g["texts"]], "share": g["share"]} for g in st.consensus(counts, lengths, metric=metric, method=p["linkage"], culling=p["culling"])],
                  "features": [{"feature": f, "x": a, "y": b} for f, a, b in zip(table.features, pca["loadings"][0], pca["loadings"][1] if len(pca["loadings"]) > 1 else pca["loadings"][0])]},
                 {"features_used": len(table.features), "distance": st.METRICS[metric], "tree": st.newick(link, names), "explained_by_two_axes": sum(pca["explained"][:2]), "feature_lengths_tried": lengths})
    label = [t.labels.get(p["label"]) for t in texts]
    if all(label) and 1 < len(set(label)) < len(texts):
        groups = st.cut(link, len(set(label)))
        rng = np.random.default_rng(seed)
        random = [stats.adjusted_rand(rng.permutation(label).tolist(), groups) for _ in range(999)]
        rand = stats.adjusted_rand(label, groups)
        out.facts[f"agreement_with_{p['label']}_groups"] = rand
        out.facts["agreement_p"] = (sum(r >= rand - 1e-12 for r in random) + 1) / 1000
    words = [len(w) for w in series]
    if min(words) < SHORTEST_TEXT:
        out.warnings.append(f"The shortest text has {min(words)} words. Below {SHORTEST_TEXT} the distances are mostly noise")
    if max(words) > 3 * min(words):
        out.warnings.append("The texts differ much in length. Repeat with equal samples: --set sample=N")
    _mixed(texts, out.warnings)
    return out


def _mixed(texts, warnings):
    for k in ("genre", "period", "form", "edition", "translation"):
        v = {t.labels.get(k) for t in texts}
        if len(v) > 1:
            warnings.append(f"The texts differ in {k}" + (" or it is not stated for some" if None in v else "") + ": this can produce the same picture as a difference between authors")


def _authorship(texts, p, seed) -> Output:
    disputed = next((t for t in texts if t.role == "disputed"), None)
    if disputed is None:
        raise Refused("Name the disputed text: --disputed ID")
    if len(disputed.words) < SHORTEST_TEXT:
        raise Refused(f"The disputed text has {len(disputed.words)} words. Under {SHORTEST_TEXT} words no attempt is made")
    warnings, known = [], []
    for t in texts:
        if t is disputed:
            continue
        if not t.labels.get("author"):
            warnings.append(f"Document {t.document} has no author label and was left out")
        elif len(t.words) < SHORTEST_TEXT:
            warnings.append(f"Document {t.document} has fewer than {SHORTEST_TEXT} words and was left out")
        else:
            known.append(t)
    labels = [t.labels["author"] for t in known]
    works = [str(t.labels.get("work") or f"document {t.document}") for t in known]
    enough = {a for a in set(labels) if len({w for w, l in zip(works, labels) if l == a}) >= 2}
    if len(enough) < 2 or len(set(labels)) < 3:
        raise Refused("Too few comparison texts: at least two authors with two works each, and a third author as control")
    if len(known) < 20:
        warnings.append(f"With {len(known)} known texts an error rate of 5 percent cannot be shown")
    if len(set(labels)) < 5:
        warnings.append("Fewer than five authors: a stranger can easily look like one of them")
    weak = [t for t in [*known, disputed] if len(t.words) < SHORT_VERSE_OR_OLD and (t.stage in ("old", "middle") or t.labels.get("genre") in ("verse", "hymn", "poetry"))]
    if weak:
        warnings.append(f"{len(weak)} verse or old texts under {SHORT_VERSE_OR_OLD} words. In tests up to half of such stretches stood nearer to another author")
    metric, sets, scores_rows, checks = _metric(p), parse_features(p["features"]), [], []
    for f in sets:
        kind, n, size = f
        name = f"{kind}:{n}:{size}"
        counts, test = [st.features(t.series(), kind, n) for t in known], st.features(disputed.series(), kind, n)
        loo = st.leave_one_out(counts, labels, n=size, metric=metric, groups=works, culling=p["culling"], permutations=p["permutations"], seed=seed)
        cal = st.calibrate(counts, labels, n=size, metric=metric, groups=works, iterations=p["iterations"], culling=p["culling"], seed=seed)
        # Only the error rates on authors who took no part in setting the limits decide whether the method may speak here.
        usable = loo["p"] is not None and loo["p"] < 0.05 and cal["known_named_right"] >= 0.5 and cal["known_named_wrong"] <= 0.1 and cal["strangers_named"] <= 0.1
        s = st.compare(counts, labels, test, n=size, metric=metric, iterations=p["iterations"], culling=p["culling"], seed=seed)
        v, who = st.verdict(s, cal)
        checks.append({"features": name, "result": v, "candidates": who, "usable": usable, "known_texts": loo["texts"], "nearest_author_right": loo["accuracy"], "mean_by_author": loo["mean_by_author"], "largest_author_share": loo["majority_share"], "p": loo["p"],
                       **{k: v for k, v in cal.items() if k != "known_texts"}})
        scores_rows += [{"features": name, "author": a, "share_of_rounds_won": s[a]["share"], "nearest_distance": s[a]["distance"]} for a in sorted(s, key=lambda a: (-s[a]["share"], s[a]["distance"], a))]
    good = [c for c in checks if c["usable"]]
    if not good:
        outcome, who, why = "undecided", [], "On the known texts of this corpus the method misses too many authors or names authors for strangers too often, so it may not be applied here."
    elif all(c["result"] == "consistent" for c in good) and len({c["candidates"][0] for c in good}) == 1 and len(good) == len(checks):
        outcome, who, why = "consistent", good[0]["candidates"], "All feature sets point to the same candidate."
    elif all(c["result"] == "inconsistent" for c in good):
        outcome, who, why = "inconsistent", [], "No feature set brings the text close enough to any candidate."
    else:
        outcome, who, why = "undecided", sorted({a for c in good for a in c["candidates"]}), "The feature sets disagree, or some of them give no clear answer."
    others = [t for t in known if t.labels["author"] in who] or known
    if disputed.labels:
        _mixed([disputed, *others], warnings)
    else:
        _mixed(known, warnings)
        warnings.append("Genre, period and edition of the disputed text are not known to the program: compare them yourself")
    statement = {"consistent": f"The analysed features are more consistent with the reference texts of {', '.join(who)} than with those of the other authors in this corpus, under the selected model.",
                 "inconsistent": "The analysed features fit none of the authors in this corpus under the selected model. The author may not be among them.",
                 "undecided": "This material and this model do not decide the question. " + why}[outcome]
    return Output({"scores": scores_rows, "checks": checks, "evidence": _evidence(known, labels, disputed, sets, who[0]) if outcome == "consistent" else []},
                  {"outcome": outcome, "candidates": who, "statement": statement + " This depends on the quality and coverage of the reference corpus.", "reason": why,
                   "all_candidates": sorted(set(labels)), "comparison_corpus": [{"document": t.document, "title": t.title, "author": t.labels["author"], "words": len(t.words)} for t in known],
                   "disputed": {"document": disputed.document, "title": disputed.title, "words": len(disputed.words)}, "features": [c["features"] for c in checks],
                   "algorithms": [st.METRICS[metric], "nearest neighbour, whole works left out", "general impostors, with limits for the score and the distance set on known texts"],
                   "validation": "Every known text was tried twice, with its author among the candidates and without. The error rates come from authors who took no part in setting the limits.",
                   "alternative_explanations": ["same genre, topic or time", "the same editor, publisher or copyist", "a translator's or a school's manner", "an author who is not in the corpus", "imitation"],
                   "limitations": ["Scores are shares of rounds won and distances, not probabilities.", "Somebody always stands nearest. Whether the author is in the corpus at all cannot be known from the text.", f"{len(set(labels))} authors and {len(known)} texts are a small corpus.", "Nothing here weighs external evidence: manuscripts, colophons, testimonies."]}, warnings)


def _evidence(known, labels, disputed, sets, author, top=15):
    """The features that bring the text closer to the candidate than to the others, for a person to look up in the concordance."""
    kind, n, size = sets[0]
    counts = [st.features(t.series(), kind, n) for t in known]
    table = st.Table.build(counts, size)
    s = st.Scale.fit(table.values, "delta")
    z, x = s.apply(table.values), s.apply(st.rows([st.features(disputed.series(), kind, n)], table.features))[0]
    own = np.array([l == author for l in labels])
    a, b = z[own].mean(0), z[~own].mean(0)
    gain = np.abs(x - b) - np.abs(x - a)
    raw = st.rows([st.features(disputed.series(), kind, n)], table.features)[0]
    return [{"feature": table.features[i], "disputed_percent": float(raw[i]), "candidate_percent": float(table.values[own][:, i].mean()), "others_percent": float(table.values[~own][:, i].mean()), "gain": float(gain[i])}
            for i in np.argsort(-gain, kind="stable")[:top] if gain[i] > 0]


def _rolling(texts, p, seed) -> Output:
    disputed = next((t for t in texts if t.role == "disputed"), None)
    if disputed is None:
        raise Refused("Name the text to go through: --disputed ID")
    known = [t for t in texts if t is not disputed and t.labels.get("author") and len(t.words) >= SHORTEST_TEXT]
    if len({t.labels["author"] for t in known}) < 2:
        raise Refused("Texts of at least two authors are needed for comparison")
    if len(disputed.words) < 2 * p["window"]:
        raise Refused(f"The text has {len(disputed.words)} words, fewer than two windows of {p['window']}")
    kind, n, size = parse_features(p["features"])[0]
    labels = [t.labels["author"] for t in known]
    counts = [st.features(t.series(), kind, n) for t in known]
    # Known texts are cut the same way, so that the reader sees how often a window goes to the wrong author.
    right = total = 0
    for i, t in enumerate(known):
        rest = [j for j in range(len(known)) if j != i and (t.labels.get("work") is None or known[j].labels.get("work") != t.labels.get("work"))]
        if labels[i] in {labels[j] for j in rest} and len({labels[j] for j in rest}) > 1 and len(t.words) >= p["window"]:
            for w in st.rolling([counts[j] for j in rest], [labels[j] for j in rest], t.series(), lambda x: st.features(x, kind, n), n=size, metric=_metric(p), window=p["window"], step=p["window"]):
                total, right = total + 1, right + (w["nearest"] == labels[i])
    rows = st.rolling(counts, labels, disputed.series(), lambda x: st.features(x, kind, n), n=size, metric=_metric(p), window=p["window"], step=p["step"])
    for r in rows:
        r["start"], r["end"] = disputed.words[r["start_word"]].start, disputed.words[r["end_word"] - 1].end
    out = Output({"windows": rows}, {"window": p["window"], "step": p["step"], "windows_by_nearest": dict(Counter(r["nearest"] for r in rows)), "known_windows": total, "known_windows_right": right / total if total else None},
                 ["The nearest author is named for every window, also when nobody in the corpus wrote it. A change of topic or scene can look like a change of hand"])
    if total == 0:
        out.warnings.append("The error rate on known texts could not be measured")
    return out


FEATURES = "words:1:200"
ANALYSES = {a.method.code: a for a in (
    Analysis(_m("words", "Word list with dispersion", "tested", "How often does each word occur and how evenly?", "count, frequency per 10,000 words, parts with the word, DP, DPnorm",
                "written forms are counted as they stand", "spelling, edition, topic", "forms of one word are apart unless lemmas are counted; dispersion depends on the parts chosen"), _words, {"unit": "form", "min_count": 1, "division": 0}),
    Analysis(_m("word", "One word in all texts", "tested", "Where and how often does this word occur?", "count, frequency per 10,000 words, places", "the search form covers the spellings meant", "spelling, edition", "homonyms are not told apart"),
             _word, {"word": "", "unit": "form", "any_spelling": False, "division": 0}),
    Analysis(_m("lexis", "Vocabulary, word and sentence length", "tested", "How varied is the vocabulary and how long are words and sentences?", "types, hapax, moving-average type-token ratio, Yule's K, lengths, punctuation",
                "the texts are divided into words and sentences alike", "length, genre, the editor's punctuation", "sentence length in old texts measures the editor's punctuation"), _lexis, {"window": 500, "division": 0}),
    Analysis(_m("phrases", "Repeated phrases", "tested", "Which word sequences return?", "sequences inside one sentence and their count", "exact repetition matters", "formulas of the genre", "changed or interrupted repetition is not found"),
             _phrases, {"unit": "form", "shortest": 3, "longest": 8, "min_count": 2, "division": 0}),
    Analysis(_m("verse", "Syllables, shairi and rhyme", "experimental", "How are the stanzas built?", "syllables of a line, word borders after the 3rd, 4th and 5th syllable of each half, letters that end all lines",
                "one vowel letter is one syllable; lines and stanzas stand as in the edition", "the editor's lines, hyphens and spelling", "made for shairi of 16 syllables; stress is not written; rhyme by letters misses near rhymes"), _verse, {}, needs=("body",)),
    Analysis(_m("collocates", "Words that go together", "tested", "Which words stand near this word more often than expected?", "joint count, expected count, logDice, mutual information, log-likelihood",
                "words near each other within a sentence are related", "topic, repeated formulas", "log-likelihood treats words as independent and is shown for orientation only"), _collocates,
             {"word": "", "unit": "form", "any_spelling": False, "span": 5, "min_count": 3, "division": 0}),
    Analysis(_m("keywords", "Words that set a group apart", "tested", "Which words are typical of one group of texts against the others?", "Zeta, difference of frequencies with interval, permutation test on texts, corrected by the largest difference in every shuffle",
                "texts are independent observations", "topic, genre, several texts by one author", "with few texts it only describes; with fewer than about ten texts in a group only very large differences are found", version="2"), _keywords,
             {"label": "author", "target": "", "unit": "form", "one_vote_per": "auto", "segment": 1000, "min_texts": 3, "permutations": 9999, "limit": 500}),
    Analysis(_m("style", "Distances and groups of texts", "tested", "Which texts are alike in the chosen features?", "distances, tree, groups that survive other feature lengths, two principal axes", "frequent features reflect habit more than topic",
                "genre, period, edition, spelling, length", "shows likeness, not authorship; a tree always shows groups"), _style,
             {"features": FEATURES, "distance": "cosine-delta", "linkage": "average", "culling": 0.0, "sample": 0, "label": "author"}),
    Analysis(_m("authorship", "Comparison of a disputed text with known authors", "experimental", "With which known author, if any, is the text consistent?", "impostors scores, nearest distances, results on known texts",
                "the true author may be missing; known texts are certainly by their authors", "genre, period, edition, translation, imitation", "conditional on the corpus; not tested on Old Georgian"), _authorship,
             {"features": "words:1:200,words:1:500", "distance": "cosine-delta", "culling": 0.0, "iterations": 100, "permutations": 999}, "C_inference"),
    Analysis(_m("rolling", "Nearest author window by window", "experimental", "Does the nearest author change inside the text?", "distances of each window", "a change of hand is longer than a window", "change of topic, scene or speaker",
                "neighbouring windows overlap and are not independent"), _rolling, {"features": FEATURES, "distance": "cosine-delta", "culling": 0.0, "window": 3000, "step": 500}),
    *narrative.ANALYSES, *characters.ANALYSES, *themes.ANALYSES, *editing.ANALYSES,
)}
