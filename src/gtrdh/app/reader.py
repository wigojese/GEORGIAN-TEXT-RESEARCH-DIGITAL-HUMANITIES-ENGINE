"""What the reader shows: a text in pages, and everything stored about a chosen place."""
import re
from functools import lru_cache

from .. import study
from ..analysis.lexical import per_10k
from ..claims import shown
from ..preprocess import find_tokenization
from ..runs import Refused

PAGE = 6000                            # letters; a page ends with a paragraph


def _layer(conn, document):
    tz, rid, *_ = find_tokenization(conn, document)
    row = conn.execute("SELECT r.body, r.layer::text, r.variant, z.stage, d.title, x.may_show_full, x.snippet_chars FROM tokenization z JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id JOIN rights_record x ON x.id=d.rights_id WHERE z.id=%s", (tz,)).fetchone()
    return tz, rid, *row


def pages(body: str) -> list[int]:
    """Where each page begins."""
    out, start = [0], 0
    for m in re.finditer(r"\n+", body):
        if m.end() - start >= PAGE and m.end() < len(body):
            start = m.end()
            out.append(start)
    return out


def text(conn, document: int, *, page=1, at=None, own_copies=False) -> dict:
    tz, rid, body, layer, variant, stage, title, full, snippet = _layer(conn, document)
    d = {"document": document, "title": title, "layer": layer, "variant": variant, "period": stage, "length": len(body)}
    heads = [{"title": body[a:b].strip()[:120], "start": a} for a, b in conn.execute("SELECT DISTINCT start_pos, end_pos FROM segment WHERE representation_id=%s AND kind='heading' ORDER BY 1", (rid,))]
    if not (full or own_copies):
        return {**d, "closed": True, "snippet": snippet, "headings": []}
    starts = pages(body)
    if at is not None:
        page = max(1, sum(s <= at for s in starts))
    if not 1 <= page <= len(starts):
        raise Refused(f"The text has pages 1 to {len(starts)}")
    a, b = starts[page - 1], starts[page] if page < len(starts) else len(body)
    words = conn.execute("SELECT start_pos, end_pos FROM token WHERE tokenization_id=%s AND kind='word' AND start_pos>=%s AND start_pos<%s ORDER BY ord", (tz, a, b)).fetchall()
    out, i = [], 0
    for m in re.finditer(r"[^\n]+", body[a:b]):
        s, e, mine = a + m.start(), a + m.end(), []
        while i < len(words) and words[i][0] < e:
            mine.append(list(words[i]))
            i += 1
        out.append({"start": s, "text": m[0], "words": mine, "heading": any(h["start"] >= s and h["start"] < e for h in heads)})
    return {**d, "closed": False, "page": page, "pages": len(starts), "from": a, "to": b, "headings": heads, "paragraphs": out, "marks": marks(conn, document, rid, a, b)}


# Finished runs never change, so their tables may stay in memory.
@lru_cache(maxsize=12)
def _table(dsn, run_id: int, name: str):
    from .. import db
    with db.connect(dsn) as c:
        return study._results(c, run_id).get(name) or []


def _newest(conn, code: str, rid: int):
    row = conn.execute("SELECT r.id FROM analysis_run r JOIN method m ON m.id=r.method_id JOIN run_input i ON i.run_id=r.id WHERE m.code=%s AND r.status='succeeded' AND i.representation_id=%s ORDER BY r.id DESC LIMIT 1", (code, rid)).fetchone()
    return row and row[0]


def _themes(conn, document, rid, a, b):
    run = _newest(conn, "themes", rid)
    return run, [x for x in (_table(conn.info.dsn, run, "places") if run else []) if x["document"] == document and x["start"] < b and x["end"] > a]


def marks(conn, document, rid, a, b) -> list[dict]:
    """What can be shown inside the text: characters of the newest register, words of the newest themes run, shared passages, places of variation."""
    out = []
    run = _newest(conn, "mentions", rid)
    if run:
        out += [{"kind": "character", "start": s, "end": e, "label": n or "გაურკვეველია"} for s, e, n in conn.execute("SELECT m.start_pos, m.end_pos, e.preferred_label FROM mention m LEFT JOIN entity e ON e.id=m.entity_id WHERE m.run_id=%s AND m.start_pos<%s AND m.end_pos>%s", (run, b, a))]
    out += [{"kind": "theme", "start": x["start"], "end": x["end"], "label": x["entry"]} for x in _themes(conn, document, rid, a, b)[1]]
    out += [{"kind": "passage", "start": x["start"], "end": x["end"], "label": f"№{x['other']} {x['title']}"} for x in passages(conn, document, rid, a, b)]
    out += [{"kind": "variant", "start": x["place"][0], "end": x["place"][1], "label": " / ".join(r["text"] or "(არ არის)" for r in x["readings"])} for x in variants(conn, document, rid, a, b)]
    return [x for x in out if x["end"] > x["start"]]


def passages(conn, document, rid, a, b) -> list[dict]:
    run = _newest(conn, "reuse", rid)
    if not run:
        return []
    out = []
    for i, x in enumerate(_table(conn.info.dsn, run, "passages"), 1):
        for me, it in (("", "other_"), ("other_", "")):
            if x[f"{me}document"] == document and x[f"{me}start"] < b and x[f"{me}end"] > a:
                out.append({"run": run, "row": i, "start": x[f"{me}start"], "end": x[f"{me}end"], "other": x[f"{it}document"], "other_start": x[f"{it}start"], "other_end": x[f"{it}end"], "class": x["class"], "shared_words": x["shared_words"], "score": x["score"]})
    titles = dict(conn.execute("SELECT id, title FROM document WHERE id = ANY(%s)", ([x["other"] for x in out],)).fetchall())
    return [{**x, "title": titles[x["other"]]} for x in out]


def variants(conn, document, rid, a, b) -> list[dict]:
    run = _newest(conn, "collation", rid)
    if not run:
        return []
    sign = next((w["siglum"] for w in _table(conn.info.dsn, run, "witnesses") if w["document"] == document), None)
    out = []
    for e in _table(conn.info.dsn, run, "entries"):
        place = next((r["places"][sign] for r in e["readings"] if sign in r["places"]), None)
        if place and place[0] < b and max(place[1], place[0] + 1) > a:
            out.append({"run": run, "entry": e["entry"], "place": place, "readings": [{"text": r["text"], "class": r["class"], "witnesses": r["witnesses"]} for r in e["readings"]]})
    return out


def at(conn, document: int, start: int, end: int, *, own_copies=False) -> dict:
    tz, rid, body, layer, variant, stage, title, full, snippet = _layer(conn, document)
    if not 0 <= start < end <= len(body):
        raise Refused(f"Choose a place between 0 and {len(body)}")
    full = full or own_copies
    tokens = conn.execute("SELECT id, form, start_pos, end_pos, sentence_id FROM token WHERE tokenization_id=%s AND kind='word' AND start_pos<%s AND end_pos>%s ORDER BY ord", (tz, end, start)).fetchall()
    if not tokens:
        raise Refused("There is no word at this place")
    s, e = tokens[0][2], tokens[-1][3]
    sentence = conn.execute("SELECT start_pos, end_pos FROM segment WHERE id=%s", (tokens[0][4],)).fetchone()
    kind = "word" if len(tokens) == 1 else "phrase" if len(tokens) <= 8 and len({t[4] for t in tokens}) == 1 else "passage"
    d = {"document": document, "kind": kind, "start": s, "end": e, "words": len(tokens), "text": shown(body[s:e], full, snippet), "sentence": list(sentence), "sentences": len({t[4] for t in tokens}), "period": stage, "layer": layer, "variant": variant}
    total = conn.execute("SELECT count(*) FROM token WHERE tokenization_id=%s AND kind='word'", (tz,)).fetchone()[0]
    if kind == "word":
        places = conn.execute("SELECT start_pos, end_pos FROM token WHERE tokenization_id=%s AND form=%s ORDER BY ord", (tz, tokens[0][1])).fetchall()
        texts, everywhere = conn.execute("SELECT count(DISTINCT v.document_id), count(DISTINCT (v.document_id, t.start_pos)) FROM token t JOIN representation r ON r.id=t.representation_id JOIN document_version v ON v.id=r.document_version_id WHERE t.form=%s", (tokens[0][1],)).fetchone()
        d.update(texts=texts, everywhere=everywhere, readings=[dict(zip(("lemma", "upos", "feats", "basis", "part", "draft", "convention"), r)) for r in conn.execute("""SELECT l.lemma, a.upos, a.feats, a.basis, a.part, s.is_draft, s.lemma_convention FROM token_analysis a JOIN annotation_set s ON s.id=a.annotation_set_id LEFT JOIN lemma l ON l.id=a.lemma_id
            WHERE a.token_id=%s AND s.id=(SELECT id FROM annotation_set WHERE tokenization_id=%s ORDER BY is_draft, checked DESC, id DESC LIMIT 1) ORDER BY a.part, a.alternative""", (tokens[0][0], tz))])
    elif kind == "phrase":
        places = [m.span() for m in re.finditer(r"(?<!\w)" + r"[\W_]+".join(re.escape(t[1]) for t in tokens) + r"(?!\w)", body)]
        of = dict(conn.execute("SELECT start_pos, sentence_id FROM token WHERE tokenization_id=%s AND kind='word' AND form = ANY(%s)", (tz, [tokens[0][1], tokens[-1][1]])).fetchall())
        last = len(tokens[-1][1])
        places = [(a, b) for a, b in places if of.get(a) == of.get(b - last)]          # a phrase does not cross the end of a sentence
    else:
        places = []
    if kind != "passage":
        d.update(count=len(places), per_10k=per_10k(len(places), total), places=[list(p) for p in places[:3000]])
        lines = []
        for a, b in places[:40]:
            x, y = max(0, a - 45), min(len(body), b + 45)
            fits = full or y - x <= snippet
            lines.append({"start": a, "left": " ".join(body[x:a].split()) if fits else None, "match": body[a:b] if fits else None, "right": " ".join(body[b:y].split()) if fits else None})
        d["lines"] = lines
    run = _newest(conn, "mentions", rid)
    d["characters"] = [{"name": n, "count": c} for n, c in conn.execute("SELECT e.preferred_label, count(*) FROM mention m JOIN entity e ON e.id=m.entity_id WHERE m.run_id=%s AND m.start_pos<%s AND m.end_pos>%s GROUP BY 1 ORDER BY 2 DESC", (run, e, s))] if run else []
    themes = {}
    trun, found = _themes(conn, document, rid, s, e)
    for x in found:
        themes[x["entry"]] = themes.get(x["entry"], 0) + 1
    d["themes"] = [{"entry": k, "count": n, "run": trun} for k, n in themes.items()]
    d["passages"] = sorted(passages(conn, document, rid, s, e), key=lambda x: -x["score"])[:20]
    d["variants"] = variants(conn, document, rid, s, e)[:30]
    d["marks"] = [dict(zip(("kind", "scheme", "by", "start", "end"), r)) for r in conn.execute("SELECT g.kind, z.scheme, a.preferred_name, g.start_pos, g.end_pos FROM segment g JOIN segment_set z ON z.id=g.segment_set_id LEFT JOIN agent a ON a.id=z.annotator_id WHERE g.representation_id=%s AND z.origin='F_human_annotation' AND g.start_pos<%s AND g.end_pos>%s ORDER BY g.start_pos", (rid, e, s))]
    d["claims"] = [dict(zip(("id", "statement", "status"), r)) for r in conn.execute("SELECT DISTINCT c.id, c.statement, c.status::text FROM claim c JOIN claim_evidence x ON x.claim_id=c.id JOIN evidence v ON v.id=x.evidence_id WHERE v.representation_id=%s AND v.start_pos<%s AND v.end_pos>%s ORDER BY 1", (rid, e, s))]
    return d
