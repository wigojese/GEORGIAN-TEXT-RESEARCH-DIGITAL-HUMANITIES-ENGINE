"""Interpretations with their grounds: statement, passages, limits, other explanations, and what a person decided."""
import os
import re
from pathlib import Path

import psycopg
import yaml
from psycopg.types.json import Jsonb

from .places import locate
from .preprocess import find_tokenization
from .runs import Method, Refused, agent, recorded

PROPOSAL = Method("model-proposal", "1", "Proposal by a language model", "experimental", "What does the model propose?", "statements, relations", "the passages are quoted from the stored text",
                  "the model may know what others wrote about the text", "a proposal is not a finding; a person must read the passages")
KINDS = {"inference": "C_inference", "measurement": "B_measurement", "annotation": "F_human_annotation"}
CATEGORIES = ("textual_passage", "computational_measurement", "scholarly_publication", "multiple_independent_sources", "statistical_inference", "interpretative_hypothesis", "unverified")


def model_run(conn, ai: dict, *, by: str, inputs, question: str):
    """A recorded run for something a language model said. The database refuses it if the text may not go to an external service."""
    if not ai.get("model") or not ai.get("prompt"):
        raise Refused("For the words of a model give ai: model, provider, external (true or false) and prompt")
    mid = conn.execute("INSERT INTO model (name, version, provider, is_external) VALUES (%s,%s,%s,%s) ON CONFLICT (name, version) DO UPDATE SET provider=excluded.provider RETURNING id",
                       (ai["model"], str(ai.get("version") or ai["model"]), ai.get("provider") or "unknown", bool(ai.get("external", True)))).fetchone()[0]
    return recorded(conn, PROPOSAL, question, by=by, parameters={"prompt": ai["prompt"]}, inputs=inputs, model_id=mid)


def body_of(conn, document: int) -> tuple[int, str]:
    rid = find_tokenization(conn, document)[1]
    return rid, conn.execute("SELECT body FROM representation WHERE id=%s", (rid,)).fetchone()[0]


def passage(conn, document: int, place: dict) -> int:
    """Store a quotation as evidence. The database checks it against the text."""
    rid, body = body_of(conn, document)
    s, e = locate(body, place)
    if e is None:
        if not place.get("from"):
            raise Refused("A passage needs an end")
        e = s + re.match(r"\s+".join(map(re.escape, str(place["from"]).split())), body[s:]).end()
    return conn.execute("INSERT INTO evidence (kind, representation_id, start_pos, end_pos, quote, prefix, suffix) VALUES ('text_span',%s,%s,%s,%s,%s,%s) RETURNING id", (rid, s, e, body[s:e], body[max(0, s - 30):s], body[e:e + 30])).fetchone()[0]


def bibliography() -> Path:
    return Path(os.environ.get("GTRDH_BIB") or Path(__file__).resolve().parents[2] / "docs/bibliography/gtr-dh.bib")


def consulted(note: str) -> str:
    """How far a source was read, from the note of its bibliography entry."""
    words = re.search(r"Status: ([A-Z ]+)", note)
    return {"READ IN PART": "part", "ABSTRACT READ": "abstract", "READ": "full"}.get(words[1].strip() if words else "", "metadata_only")


def _publication(conn, key: str, bib) -> int:
    path = Path(bib or bibliography())
    entry = re.search(rf"^@\w+\{{{re.escape(key)},\n(.*?)^\}}", path.read_text(encoding="utf-8"), re.S | re.M) if path.exists() else None
    if entry is None:
        raise Refused(f"'{key}' is not in the bibliography {path.name}")
    get = lambda f: (re.search(rf"^\s*{f} = \{{+(.*?)\}}+,?$", entry[1], re.M) or [None, ""])[1]
    note = get("note")
    status = consulted(note)
    if status == "metadata_only":
        raise Refused(f"'{key}' was not consulted, so it cannot support a claim. Read it first")
    return conn.execute("INSERT INTO publication (bib_key, csl, url, doi, consulted, locator_note) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (bib_key) DO UPDATE SET consulted=excluded.consulted RETURNING id",
                        (key, Jsonb({k: get(k) for k in ("title", "author", "year")}), get("url") or None, get("doi") or None, status, note)).fetchone()[0]


def _evidence(conn, e: dict, bib) -> int:
    if e.get("document"):
        return passage(conn, e["document"], e)
    if e.get("publication"):
        if not e.get("locator"):
            raise Refused(f"Say where in '{e['publication']}': locator")
        return conn.execute("INSERT INTO evidence (kind, publication_id, locator) VALUES ('publication',%s,%s) RETURNING id", (_publication(conn, e["publication"], bib), e["locator"])).fetchone()[0]
    if e.get("run"):
        row = conn.execute("SELECT x.id FROM run_result x JOIN analysis_run r ON r.id=x.run_id WHERE x.run_id=%s AND x.kind=%s AND r.status='succeeded'", (e["run"], e.get("result") or "facts")).fetchone()
        if row is None:
            raise Refused(f"Run {e['run']} has no result '{e.get('result') or 'facts'}'")
        return conn.execute("INSERT INTO evidence (kind, run_result_id, locator) VALUES ('run_result',%s,%s) RETURNING id", (row[0], e.get("locator"))).fetchone()[0]
    raise Refused("Evidence is a passage (document, from, to), a run (run, result) or a publication (publication, locator)")


def add(conn, sheet: dict, *, by: str, bib=None) -> int:
    kind, category, ai = sheet.get("kind", "inference"), sheet.get("category", "interpretative_hypothesis"), sheet.get("ai")
    if not (sheet.get("statement") or "").strip():
        raise Refused("The claim has no statement")
    if kind not in KINDS or category not in CATEGORIES:
        raise Refused(f"kind is one of {', '.join(KINDS)}; category is one of {', '.join(CATEGORIES)}")
    for f, why in (("evidence", "at least one passage, run or publication"), ("limitations", "what the claim does not show"), ("alternatives", "how else the same evidence could be explained")):
        if not sheet.get(f):
            raise Refused(f"A claim needs {f}: {why}")
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")

    def store(run_id):
        cid = conn.execute("INSERT INTO claim (statement, origin, category, run_id, ai_assisted, limitations, alternatives, supersedes_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                           (sheet["statement"], "E_llm_interpretation" if ai else KINDS[kind], category, run_id, bool(ai), sheet["limitations"], sheet["alternatives"], sheet.get("supersedes"))).fetchone()[0]
        for e in sheet["evidence"]:
            stance = e.get("stance", "supports")
            if stance not in ("supports", "contradicts", "context"):
                raise Refused("stance is supports, contradicts or context")
            conn.execute("INSERT INTO claim_evidence (claim_id, evidence_id, stance) VALUES (%s,%s,%s)", (cid, _evidence(conn, e, bib), stance))
        conn.execute("INSERT INTO claim_review (claim_id, reviewer_id, decision, note) VALUES (%s,%s,'proposed',%s)", (cid, agent(conn, by), "entered"))
        return cid
    if ai:
        texts = sorted({body_of(conn, e["document"])[0] for e in sheet["evidence"] if e.get("document")})
        with model_run(conn, ai, by=by, inputs=texts, question=sheet["statement"][:200]) as run:
            return store(run.id)
    with conn.transaction():
        cid = store(None)
    conn.commit()
    return cid


def show(conn, claim_id: int) -> dict:
    row = conn.execute("""SELECT c.statement, c.origin::text, c.category::text, c.status::text, c.ai_assisted, c.limitations, c.alternatives, c.run_id, m.name, c.supersedes_id FROM claim c LEFT JOIN analysis_run r ON r.id=c.run_id LEFT JOIN model m ON m.id=r.model_id WHERE c.id=%s""", (claim_id,)).fetchone()
    if row is None:
        raise Refused(f"There is no claim {claim_id}")
    out = {"id": claim_id, **dict(zip(("statement", "origin", "category", "status", "ai_assisted", "limitations", "alternatives", "run", "model", "supersedes"), row)), "evidence": [], "reviews": []}
    for stance, kind, doc, s, e, q, full, n, run, res, key, loc in conn.execute("""SELECT ce.stance, e.kind, d.id, e.start_pos, e.end_pos, e.quote, x.may_show_full, x.snippet_chars, rr.run_id, rr.kind, p.bib_key, e.locator FROM claim_evidence ce JOIN evidence e ON e.id=ce.evidence_id
            LEFT JOIN representation r ON r.id=e.representation_id LEFT JOIN document_version v ON v.id=r.document_version_id LEFT JOIN document d ON d.id=v.document_id LEFT JOIN rights_record x ON x.id=d.rights_id
            LEFT JOIN run_result rr ON rr.id=e.run_result_id LEFT JOIN publication p ON p.id=e.publication_id WHERE ce.claim_id=%s ORDER BY e.id""", (claim_id,)):
        out["evidence"].append({"stance": stance, "kind": kind, **({"document": doc, "place": [s, e], "quote": shown(q, full, n)} if kind == "text_span" else {"run": run, "result": res, "locator": loc} if kind == "run_result" else {"publication": key, "locator": loc})})
    out["reviews"] = [{"by": b, "decision": d, "note": n, "at": t} for b, d, n, t in conn.execute("SELECT a.preferred_name, r.decision::text, r.note, r.reviewed_at FROM claim_review r JOIN agent a ON a.id=r.reviewer_id WHERE r.claim_id=%s AND r.decision<>'proposed' ORDER BY r.id", (claim_id,))]
    return out


def shown(quote, full, limit):
    return quote if full or len(quote) <= limit else quote[:limit].rstrip() + "…" if limit else None


def listing(conn, document=None) -> list[dict]:
    rows = conn.execute("""SELECT c.id, c.status::text, c.origin::text, c.statement, count(ce.evidence_id) FROM claim c LEFT JOIN claim_evidence ce ON ce.claim_id=c.id LEFT JOIN evidence e ON e.id=ce.evidence_id LEFT JOIN representation r ON r.id=e.representation_id LEFT JOIN document_version v ON v.id=r.document_version_id
        GROUP BY c.id HAVING %(d)s::bigint IS NULL OR bool_or(v.document_id=%(d)s) ORDER BY c.id""", {"d": document}).fetchall()
    return [dict(zip(("id", "status", "origin", "statement", "evidence"), r)) for r in rows]


def review(conn, claim_id: int, decision: str, *, by: str, note=None):
    if decision not in ("confirmed", "rejected", "revised"):
        raise Refused("The decision is confirmed, rejected or revised")
    show(conn, claim_id)
    try:
        with conn.transaction():
            conn.execute("INSERT INTO claim_review (claim_id, reviewer_id, decision, note) VALUES (%s,%s,%s,%s)", (claim_id, agent(conn, by), decision, note))
            conn.execute("UPDATE claim SET status=%s WHERE id=%s", (decision, claim_id))
        conn.commit()
    except psycopg.errors.RaiseException as e:
        raise Refused(e.diag.message_primary) from e


def read(path) -> dict:
    sheet = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(sheet, dict):
        raise Refused("The file does not hold a claim")
    return sheet
