"""HTTP side of the interface. It adds no research logic: every answer comes from the functions the command line uses.

One person, one computer: the server listens on 127.0.0.1, asks for the key printed at the start, accepts requests only under its own address
and refuses writes that come from another web page.
"""
import hmac
import io
import json
import re
import tempfile
import zipfile
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote, urlsplit

import psycopg
import yaml
from fastapi import FastAPI, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from .. import __version__, charts, claims, db, drawing, importer, labels, metadata, preprocess, study
from ..characters import cast
from ..editing import apparatus, export, witnesses
from ..ingestion import ImportRefused, extract
from ..narrative import units
from ..preprocessing import profiles, tokenize
from ..reporting import build, write
from ..runs import Refused
from ..store import StoreError
from ..themes import links, lists
from ..visual import adapters, compose, publish, registry, saved, spec
from . import reader, sections

STATIC = Path(__file__).parent / "static"
FONTS = Path(__file__).resolve().parents[1] / "fonts"
KEPT = (".ttf", ".woff2")                          # letters do not change, so the browser may keep them for a day
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".ttf": "font/ttf", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}
FILES = {"/": STATIC / "index.html", "/static/app.js": STATIC / "app.js", "/static/app.css": STATIC / "app.css", **{f"/static/{f.name}": f for f in [*FONTS.glob("*.ttf"), *publish.STATIC.iterdir()] if f.is_file()}}
SUFFIXES = {".txt", ".md", ".html", ".htm", ".xml", ".tei", ".conllu", ".docx", ".doc", ".pdf", ".epub", ".csv", ".tsv", ".json", ".jsonl"}
CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
LOCAL = {"127.0.0.1", "localhost", "[::1]"}
SHEETS = {"themes": lists.TEMPLATE, "witnesses": witnesses.TEMPLATE, "cast": None, "units": None, "claim": """statement: ''
kind: inference            # or measurement, annotation
category: interpretative_hypothesis
evidence:
  - {document: 0, from: 'პირველი სიტყვები', to: 'ბოლო სიტყვები'}
  # - {run: 0, result: words}
  # - {publication: გასაღები, locator: 'გვ. 1'}
limitations: ''
alternatives: ''
""", "link": """a: {document: 0, from: '', to: ''}
b: {document: 0, from: '', to: ''}
class: shared_expression   # exact_quotation, near_quotation, paraphrase, shared_motif, common_source, translation, possible_borrowing, demonstrable_borrowing
direction: undecided       # a_from_b, b_from_a, common_source
note: ''
"""}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Analyse(Strict):
    method: str
    documents: list[int] | None = None
    corpus: str | None = None
    disputed: int | None = None
    params: dict[str, str | int | float | bool] = {}


class Corpus(Strict):
    name: str
    purpose: str
    frame: str


class Members(Strict):
    documents: list[int]
    labels: dict[str, str] = {}
    role: str = "reference"


class Sheet(Strict):
    text: str
    document: int | None = None


class Decision(Strict):
    decision: str
    note: str | None = None
    kind: str | None = None
    direction: str | None = None


class Judgement(Strict):
    witness: str
    judgement: str
    reason: str
    against: str | None = None
    cause: str | None = None


class ReportAsk(Strict):
    sheet: dict[str, Any]
    format: str
    private: bool = False


class Places(Strict):
    places: list[tuple[int, int, int]]


class SaveView(Strict):
    view: spec.View
    replaces: int | None = None


class SaveStory(Strict):
    text: str = ""                     # the sheet, as the person wrote it
    story: spec.Story | None = None    # or the same from the editor
    replaces: int | None = None


class Look(Strict):
    story: spec.Story


class Runs(Strict):
    runs: list[int] = Field(min_length=1, max_length=20)


class NewProposal(Runs):
    text: str
    maker: str


class Decided(Strict):
    story: spec.Story
    decisions: list[str]


class Limit:
    """Counts the bytes of a request while they come in, so that a file with a false length is stopped too."""
    def __init__(self, app, most):
        self.app, self.most = app, most

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        seen, declared = 0, dict(scope["headers"]).get(b"content-length", b"0")
        if declared.isdigit() and int(declared) > self.most:
            return await _message("ფაილი ან მოთხოვნა დასაშვებზე დიდია", 413)(scope, receive, send)

        async def counted():
            nonlocal seen
            m = await receive()
            seen += len(m.get("body", b""))
            if seen > self.most:
                raise OverflowError("The request is larger than the limit")
            return m
        await self.app(scope, counted, send)


def _message(text, status=400):
    return JSONResponse({"message": text}, status)


def attachment(data: bytes, name: str, kind: str) -> Response:
    return Response(data, media_type=kind, headers={"Content-Disposition": f"attachment; filename=\"gtrdh{Path(name).suffix}\"; filename*=UTF-8''{quote(name)}"})


def _why(error: str | None) -> str | None:
    """Why a run failed. The stored text begins with the kind of the error."""
    return error and labels.refusal(re.sub(r"^\w+: ", "", error))


def create(*, dsn=None, store, by: str, token: str, own_copies=False, max_upload=50_000_000) -> FastAPI:
    app = FastAPI(title="gtrdh", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    open_db = lambda: db.connect(dsn)

    @app.middleware("http")
    async def gate(request: Request, go):
        host = urlsplit(f"//{request.headers.get('host', '')}")
        name = f"[{host.hostname}]" if ":" in (host.hostname or "") else host.hostname
        given = request.query_params.get("key") if request.url.path == "/" else None
        known = hmac.compare_digest(request.cookies.get("gtrdh", "").encode(), token.encode())
        entering = given is not None and hmac.compare_digest(given.encode(), token.encode())
        if name not in LOCAL or not (known or entering):
            return _message("გვერდი მხოლოდ ამ კომპიუტერიდან იხსნება, იმ მისამართით, რომელიც პროგრამამ გაშვებისას დაწერა", 403)
        if request.method not in ("GET", "HEAD"):
            origin = urlsplit(request.headers.get("origin") or "")
            if origin.netloc != request.headers.get("host") or origin.scheme not in ("http", "https"):
                return _message("მოთხოვნა სხვა გვერდიდან მოვიდა", 403)
        r = await go(request)
        r.headers.update({"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store" if not request.url.path.endswith(KEPT) else "max-age=86400"})
        if entering:
            r.set_cookie("gtrdh", token, httponly=True, samesite="strict")
        return r
    app.add_middleware(Limit, most=max_upload)

    # ---------- refusals ----------
    def refused(request, e):
        return _message(labels.refusal(" ".join(str(e).split())))
    for kind in (Refused, ImportRefused, StoreError, LookupError, ValueError, yaml.YAMLError):
        app.add_exception_handler(kind, refused)

    @app.exception_handler(ValidationError)
    def invalid(request, e):
        if e.title in ("Story", "View"):
            return _message(labels.sheet_errors(e.errors()))
        return _message("; ".join(f"{labels.FIELDS.get(str(x['loc'][1]), x['loc'][1]) if len(x['loc']) > 1 else '.'.join(map(str, x['loc']))}: {labels.refusal(x['msg'].removeprefix('Value error, '))}" for x in e.errors()))

    @app.exception_handler(psycopg.Error)
    def database(request, e):
        if isinstance(e, psycopg.OperationalError):
            return _message("მონაცემთა ბაზასთან კავშირი არ არის. შეამოწმეთ, მუშაობს თუ არა PostgreSQL", 503)
        if isinstance(e, psycopg.errors.UndefinedTable):
            return _message("ბაზა მომზადებული არ არის. გაუშვით: gtrdh db migrate", 503)
        return _message(labels.refusal(" ".join((e.diag.message_primary or "ბაზამ მოთხოვნა არ მიიღო").split())))

    @app.exception_handler(OverflowError)
    def large(request, e):
        return _message("ფაილი ან მოთხოვნა დასაშვებზე დიდია", 413)

    # ---------- files of the page ----------
    @app.get("/")
    def index():
        return FileResponse(FILES["/"], media_type=TYPES[".html"])

    @app.get("/static/{name}")
    def static(name: str):
        f = FILES.get(f"/static/{name}")
        return FileResponse(f, media_type=TYPES[f.suffix]) if f else _message("ასეთი ფაილი არ არის", 404)

    # ---------- start, home, documents ----------
    @app.get("/api/start")
    def start():
        return {"version": __version__, "by": by, "own_copies": own_copies, "max_upload": max_upload, "areas": sections.AREAS, "sections": sections.SECTIONS, "fields": labels.FIELDS, "values": labels.VALUES, "problems": labels.PROBLEMS, "columns": labels.COLUMNS, "tables": labels.TABLES, "settings": labels.SETTINGS, "visual": registry.catalogue(), "periods": list(tokenize.RULES),
                "methods": {c: {"name": labels.METHODS[c].name, "question": labels.METHODS[c].question, "limits": labels.METHODS[c].limits, "maturity": a.method.maturity, "version": a.method.version, "variables": a.method.variables, "defaults": a.defaults, "one": "one" in a.needs, "disputed": c in ("authorship", "rolling", "names"), "needs": a.needs} for c, a in study.ANALYSES.items()}}

    @app.get("/api/home")
    def home():
        with open_db() as c:
            n = c.execute("SELECT (SELECT count(*) FROM document), (SELECT count(*) FROM token WHERE kind='word' AND tokenization_id IN (SELECT max(z.id) FROM tokenization z JOIN representation r ON r.id=z.representation_id GROUP BY r.document_version_id)), (SELECT count(*) FROM analysis_run r JOIN method m ON m.id=r.method_id WHERE m.code = ANY(%s) AND r.status='succeeded')", (list(study.ANALYSES),)).fetchone()
            waiting = dict(c.execute("SELECT 'claims', count(*) FROM claim WHERE status='proposed' UNION ALL SELECT 'links', count(*) FROM text_link WHERE status='proposed' UNION ALL SELECT 'relations', count(*) FROM entity_relation WHERE status='proposed'"
                                     " UNION ALL SELECT 'editions', count(DISTINCT subject_id) FROM document_metadata WHERE property='edition' AND value->>'status'='unknown'").fetchall())
            problems = [dict(zip(("document", "title", "code", "message", "count"), r)) for r in c.execute("SELECT d.id, d.title, p.code, p.message, p.cases FROM import_problem p JOIN document_version v ON v.run_id=p.run_id JOIN document d ON d.id=v.document_id WHERE p.severity<>'info' ORDER BY p.code='repeated-passage' DESC, p.cases DESC LIMIT 12")]
            return {"documents": n[0], "words": n[1], "runs": n[2], "waiting": waiting, "problems": problems, "recent": _runs(c, limit=8)}

    @app.get("/api/documents")
    def documents():
        with open_db() as c:
            rows = c.execute("""SELECT d.id, d.title, z.stage, z.words, x.may_show_full, x.may_export_derived, x.may_export_text, EXISTS (SELECT 1 FROM annotation_set a WHERE a.tokenization_id=z.id),
                (SELECT value->>'value' FROM document_metadata m WHERE m.subject_id=d.id AND m.property='author' ORDER BY m.id DESC LIMIT 1), (SELECT value->>'value' FROM document_metadata m WHERE m.subject_id=d.id AND m.property='genre' ORDER BY m.id DESC LIMIT 1)
                FROM document d JOIN rights_record x ON x.id=d.rights_id LEFT JOIN LATERAL (SELECT z.id, z.stage, (SELECT count(*) FROM token t WHERE t.tokenization_id=z.id AND t.kind='word') words FROM tokenization z JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=d.id ORDER BY z.id DESC LIMIT 1) z ON true ORDER BY d.id""").fetchall()
        return [dict(zip(("id", "title", "period", "words", "full", "derived", "export", "readings", "author", "genre"), r)) for r in rows]

    @app.get("/api/documents/{document}")
    def one(document: int):
        with open_db() as c:
            row = c.execute("SELECT d.title, to_jsonb(r) - 'id' FROM document d JOIN rights_record r ON r.id=d.rights_id WHERE d.id=%s", (document,)).fetchone()
            if row is None:
                raise Refused(f"There is no document {document}")
            meta = c.execute("SELECT property, value->>'status', value->'value', certainty, source_note, date_from, date_to, recorded_at FROM document_metadata WHERE subject_id=%s ORDER BY id DESC", (document,)).fetchall()
            layers = c.execute("SELECT v.version_no, r.layer::text, r.variant, length(r.body), f.sha256, f.original_name FROM document_version v JOIN source_file f ON f.id=v.source_file_id JOIN representation r ON r.document_version_id=v.id WHERE v.document_id=%s ORDER BY 1, r.id", (document,)).fetchall()
            problems = c.execute("SELECT p.severity, p.code, p.cases, p.message, p.start_pos FROM import_problem p JOIN document_version v ON v.run_id=p.run_id WHERE v.document_id=%s ORDER BY p.id", (document,)).fetchall()
            marked = units.sets(c, document)
        return {"id": document, "title": row[0], "rights": row[1], "metadata": [dict(zip(("field", "status", "value", "certainty", "source", "from", "to", "at"), m)) for m in meta], "layers": [dict(zip(("version", "layer", "variant", "characters", "sha256", "file"), l)) for l in layers],
                "problems": [dict(zip(("severity", "code", "count", "message", "start"), p)) for p in problems], "marks": marked}

    @app.post("/api/documents/{document}/metadata")
    def statements(document: int, fields: dict[str, Any]):
        checked = TypeAdapter(dict[str, metadata.MetaField]).validate_python(fields)
        metadata.check_fields(checked)
        with open_db() as c:
            importer.set_metadata(c, document, checked, by=by)
        return {"recorded": len(checked)}

    @app.get("/api/documents/{document}/text")
    def text(document: int, page: int = 1, at: int | None = None):
        with open_db() as c:
            return reader.text(c, document, page=page, at=at, own_copies=own_copies)

    @app.get("/api/documents/{document}/at")
    def place(document: int, start: int, end: int):
        with open_db() as c:
            return reader.at(c, document, start, end, own_copies=own_copies)

    @app.get("/api/documents/{document}/tei")
    def tei(document: int):
        with open_db() as c:
            return attachment(export.document(c, document), f"text-{document}.tei.xml", "application/xml")

    @app.get("/api/concordance")
    def concordance(word: str, documents: Annotated[list[int] | None, Query()] = None, corpus: str | None = None, any_spelling: bool = False, starts_with: bool = False, lemma: bool = False, limit: int = 300):
        with open_db() as c:
            return study.concordance(c, word, documents=documents, corpus=corpus, any_spelling=any_spelling, starts_with=starts_with, lemma=lemma, limit=min(limit, 2000))

    # ---------- import ----------
    def temporary(file: UploadFile, folder: str) -> Path:
        name = re.split(r"[\\/]", file.filename or "")[-1].lstrip(".").replace("\x00", "")[-120:]
        path = Path(folder, name or "file")
        if path.suffix.lower() not in SUFFIXES:
            raise Refused(f"This kind of file cannot be read: {path.suffix or 'no ending'}. Known: {', '.join(sorted(SUFFIXES))}")
        with open(path, "xb") as out:
            while block := file.file.read(1 << 20):
                out.write(block)
        return path

    @app.post("/api/inspect")
    def inspect(file: Annotated[UploadFile, File()], section: Annotated[str | None, Form()] = None):
        with tempfile.TemporaryDirectory() as d:
            x = extract(temporary(file, d), section=section or None)
        main = x.main if x.layers else None
        return {"reader": x.kind, "characters": len(main.text) if main else 0, "text": main.text[:1500] if main else "", "headings": [main.text[m.start:m.end] for m in main.marks if m.kind == "heading"][:200] if main else [], "hints": x.hints, "problems": [{**asdict(p), "severity": p.severity} for p in x.problems]}

    @app.post("/api/import")
    def bring(file: Annotated[UploadFile, File()], record: Annotated[str, Form()], period: Annotated[str, Form()], section: Annotated[str | None, Form()] = None):
        checked = metadata.ImportRecord.model_validate(json.loads(record))
        if period not in tokenize.RULES:
            raise Refused(f"period is one of: {', '.join(tokenize.RULES)}")
        with tempfile.TemporaryDirectory() as d, open_db() as c:
            r = importer.import_file(c, store, temporary(file, d), checked, by=by, section=section or None)
            t = preprocess.tokenize_document(c, r.document_id, period, by=by)
        return {"document": r.document_id, "words": t.words, "sentences": t.sentences, "problems": r.problems}

    # ---------- corpora ----------
    @app.get("/api/corpora")
    def corpora():
        with open_db() as c:
            rows = c.execute("SELECT c.name, c.purpose, c.sampling_frame, v.version, v.frozen_at, (SELECT count(*) FROM corpus_member m WHERE m.corpus_version_id=v.id) FROM corpus c JOIN LATERAL (SELECT * FROM corpus_version x WHERE x.corpus_id=c.id ORDER BY id DESC LIMIT 1) v ON true ORDER BY c.name").fetchall()
        return [dict(zip(("name", "purpose", "frame", "version", "frozen", "texts"), r)) for r in rows]

    @app.get("/api/corpora/{name}")
    def corpus(name: str):
        with open_db() as c:
            vid, version, frozen = study.corpus_version(c, name)
            return {"name": name, "version": version, "frozen": frozen, "texts": study.corpus_members(c, vid)}

    @app.post("/api/corpora")
    def corpus_new(x: Corpus):
        if not (x.name.strip() and x.purpose.strip() and x.frame.strip()):
            raise Refused("A corpus needs a name, a purpose and what its texts were chosen from")
        with open_db() as c:
            study.corpus_create(c, x.name.strip(), purpose=x.purpose, sampling_frame=x.frame)
        return {"name": x.name.strip()}

    @app.post("/api/corpora/{name}/texts")
    def corpus_fill(name: str, x: Members):
        with open_db() as c:
            for d in x.documents:
                study.corpus_add(c, name, d, role=x.role, labels=x.labels)
        return {"added": len(x.documents)}

    @app.post("/api/corpora/{name}/freeze")
    def corpus_close(name: str):
        with open_db() as c:
            return study.corpus_freeze(c, name)

    # ---------- analyses ----------
    def _runs(c, *, method=None, document=None, limit=100):
        rows = c.execute("""SELECT r.id, m.code, r.status, r.error, r.started_at, a.preferred_name, r.parameters->'settings', r.repeats_run_id, (SELECT count(*) FROM run_input i WHERE i.run_id=r.id),
            (SELECT string_agg(DISTINCT d.title, ', ') FROM (SELECT * FROM run_input i WHERE i.run_id=r.id LIMIT 3) i JOIN representation p ON p.id=i.representation_id JOIN document_version v ON v.id=p.document_version_id JOIN document d ON d.id=v.document_id)
            FROM analysis_run r JOIN method m ON m.id=r.method_id LEFT JOIN agent a ON a.id=r.started_by WHERE m.code = ANY(%(m)s) AND (%(d)s::bigint IS NULL OR EXISTS (SELECT 1 FROM run_input i JOIN representation p ON p.id=i.representation_id JOIN document_version v ON v.id=p.document_version_id WHERE i.run_id=r.id AND v.document_id=%(d)s))
            ORDER BY r.id DESC LIMIT %(n)s""", {"m": [x for x in method or study.ANALYSES if x in study.ANALYSES], "d": document, "n": min(limit, 500)}).fetchall()
        out = []
        for run, code, status, error, at, who, settings, repeats, texts, titles in rows:
            changed = {k: v for k, v in (settings or {}).items() if v != study.ANALYSES[code].defaults.get(k)}
            out.append({"run": run, "method": code, "name": labels.METHODS[code].name, "status": status, "error": _why(error), "at": at, "by": who, "settings": changed, "repeats": repeats, "texts": texts, "titles": titles})
        return out

    @app.get("/api/runs")
    def runs(method: Annotated[list[str] | None, Query()] = None, document: int | None = None, limit: int = 60):
        with open_db() as c:
            return _runs(c, method=method, document=document, limit=limit)

    @app.post("/api/analyse")
    def analyse(x: Analyse):
        if x.method not in study.ANALYSES:
            raise Refused(f"There is no analysis '{x.method}'")
        with open_db() as c:
            return {"run": study.analyse(c, x.method, by=by, documents=x.documents, corpus=x.corpus, disputed=x.disputed, params=x.params).run_id}

    @app.get("/api/runs/{run}")
    def result(run: int):
        with open_db() as c:
            r = study.show_run(c, run)
            if r["method"] not in study.ANALYSES:
                raise Refused(f"Run {run} is not a finished analysis")
            m, p, done = labels.METHODS[r["method"]], r["parameters"], r["status"] == "succeeded"
            inputs = [dict(zip(("document", "title"), x)) for x in c.execute("SELECT DISTINCT d.id, d.title FROM run_input i JOIN representation r ON r.id=i.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id WHERE i.run_id=%s ORDER BY 1", (run,))]
            corpus = c.execute("SELECT c.name, v.version FROM analysis_run r JOIN corpus_version v ON v.id=r.corpus_version_id JOIN corpus c ON c.id=v.corpus_id WHERE r.id=%s", (run,)).fetchone()
            res = r["results"]
            tables = [{"name": k, "title": labels.TABLES.get(k, k), "total": len(v), "columns": list(dict.fromkeys(q for x in v[:300] for q in x)), "rows": v[:300]} for k, v in res.items() if k != "facts" and v]
            return {"run": run, "method": r["method"], "name": m.name, "question": m.question, "limits": m.limits, "maturity": r["maturity"], "version": r["method_version"], "status": r["status"], "error": _why(r["error"]), "by": r["by"], "started": r["started"], "finished": r["finished"], "seed": r["seed"], "environment": r["environment"], "repeats": r["repeats"],
                    "settings": {labels.SETTINGS.get(k, k): v for k, v in (p.get("settings") or {}).items()}, "warnings": [labels.warning(w) for w in p.get("warnings") or []], "texts": inputs, "corpus": corpus and {"name": corpus[0], "version": corpus[1]},
                    "facts": labels.facts(res["facts"]) if done else [], "tables": tables, "figures": [asdict(f) for f in drawing.of_run(c, run)] if done else [], "origin": labels.ORIGINS[study.ANALYSES[r["method"]].facts_origin[0]], "may_export": not study.closed_documents(c, run)}

    @app.post("/api/runs/{run}/repeat")
    def repeat(run: int):
        with open_db() as c:
            r = study.repeat(c, run, by=by)
            return {"run": r.run_id, "same": r.same}

    @app.get("/api/runs/{run}/file/{kind}")
    def leave(run: int, kind: str, picture: str | None = None):
        with open_db() as c, tempfile.TemporaryDirectory() as d:
            out = Path(d, "x")
            if kind == "csv":
                study.export_csv(c, run, out)
                return attachment(out.read_bytes(), f"run-{run}.csv", "text/csv; charset=utf-8")
            if kind == "svg":
                drawing.write(c, run, out, picture)
                return attachment(out.read_bytes(), f"run-{run}.svg", "image/svg+xml")
            if closed := study.closed_documents(c, run):
                raise Refused(f"The rights record does not allow the export of derived data for document(s) {', '.join(map(str, closed))}")
            r = study.show_run(c, run)
            if kind == "json":
                return attachment(json.dumps(r, ensure_ascii=False, indent=2, default=str).encode(), f"run-{run}.json", "application/json")
            if kind == "graphml" and r["method"] in ("network", "reuse", "likeness"):
                return attachment(charts.graphml(r["results"]), f"run-{run}.graphml", "application/xml")
            if kind == "geojson" and r["method"] == "themes":
                return attachment(json.dumps(charts.geojson(r["results"]), ensure_ascii=False, indent=1).encode(), f"run-{run}.geojson", "application/geo+json")
        raise Refused(f"Run {run} cannot leave as '{kind}'")

    # ---------- what people decide ----------
    @app.get("/api/runs/{run}/passages")
    def shared(run: int, document: int | None = None, offset: int = 0, limit: int = 30):
        with open_db() as c:
            return links.passages(c, run, document=document, limit=min(limit, 200), offset=offset)

    @app.post("/api/runs/{run}/passages/{row}/keep")
    def keep(run: int, row: int):
        with open_db() as c:
            return {"link": links.keep(c, run, row, by=by)}

    @app.get("/api/runs/{run}/variants")
    def variants(run: int, kind: Annotated[list[str] | None, Query()] = None, offset: int = 0, limit: int = 40):
        with open_db() as c:
            return apparatus.show(c, run, kinds=kind, limit=min(limit, 200), offset=offset)

    @app.post("/api/runs/{run}/variants/{entry}")
    def judge(run: int, entry: int, x: Judgement):
        with open_db() as c:
            return {"judgement": apparatus.judge(c, run, entry, x.witness, x.judgement, by=by, reason=x.reason, against=x.against, cause=x.cause)}

    @app.get("/api/links")
    def link_list(document: int | None = None):
        with open_db() as c:
            return links.listing(c, document)

    @app.post("/api/links/{n}")
    def link_review(n: int, x: Decision):
        with open_db() as c:
            links.review(c, n, x.decision, by=by, kind=x.kind, direction=x.direction, note=x.note)
        return {"link": n}

    @app.get("/api/claims")
    def claim_list(document: int | None = None):
        with open_db() as c:
            return [claims.show(c, x["id"]) for x in claims.listing(c, document)]

    @app.post("/api/claims/{n}")
    def claim_review(n: int, x: Decision):
        with open_db() as c:
            claims.review(c, n, x.decision, by=by, note=x.note)
        return {"claim": n}

    @app.get("/api/relations/{document}")
    def relations(document: int):
        with open_db() as c:
            return cast.relations(c, document)

    @app.post("/api/relations/{document}/{n}")
    def relation_review(document: int, n: int, x: Decision):
        with open_db() as c:
            cast.review(c, n, x.decision, by=by, note=x.note)
        return {"relation": n}

    @app.get("/api/sheets/{kind}")
    def sheet(kind: str, document: int | None = None):
        if kind not in SHEETS:
            return _message("ასეთი ფორმა არ არის", 404)
        with open_db() as c:
            if kind in ("cast", "units"):
                if document is None:
                    raise Refused("Name one document")
                return {"template": cast.template(c, document) if kind == "cast" else units.template(c, document), "stored": []}
            stored = lists.listing(c) if kind == "themes" else witnesses.listing(c) if kind == "witnesses" else []
        return {"template": SHEETS[kind], "stored": stored}

    @app.post("/api/sheets/{kind}")
    def sheet_add(kind: str, x: Sheet):
        if kind not in SHEETS:
            return _message("ასეთი ფორმა არ არის", 404)
        data = yaml.safe_load(x.text)
        if not isinstance(data, dict):
            raise Refused("The sheet is empty")
        if kind in ("cast", "units") and x.document is None:
            raise Refused("Name one document")
        with open_db() as c:
            if kind == "cast":
                r = cast.add(c, x.document, data, by=by)
                return {"number": r["run_id"], "details": r}
            if kind == "units":
                return {"number": units.add(c, x.document, data, by=by)}
            return {"number": {"themes": lists.add, "witnesses": witnesses.add, "claim": claims.add, "link": links.add}[kind](c, data, by=by)}

    # ---------- views and stories ----------
    @app.get("/api/visual/data")
    def visual_data(run: Annotated[list[int], Query()]):
        with open_db() as c:
            return adapters.data(c, run)

    @app.post("/api/visual/passages")
    def visual_passages(x: Places):
        with open_db() as c:
            return adapters.passages(c, x.places, own_copies=own_copies)

    @app.get("/api/visual/saved")
    def visual_saved():
        with open_db() as c:
            return {**saved.listing(c), "proposals": compose.listing(c)}

    @app.get("/api/visual/views/{n}")
    def view_one(n: int):
        with open_db() as c:
            x = saved.view(c, n)
            got = adapters.data(c, x["view"].runs)
            return {**x, "view": x["view"].model_dump(), "data": got, "description": spec.describe(x["view"], got)}

    @app.post("/api/visual/views")
    def view_save(x: SaveView):
        with open_db() as c:
            return {"view": saved.save_view(c, x.view, by=by, replaces=x.replaces)}

    @app.get("/api/visual/stories/{n}")
    def story_one(n: int):
        with open_db() as c:
            x = saved.story(c, n)
            body, got = publish.opened(c, x["story"])
            return {**x, "story": body, "raw": x["story"].model_dump(), "sheet": yaml.safe_dump(x["story"].model_dump(exclude_defaults=True), allow_unicode=True, sort_keys=False, width=1000), "data": got}

    @app.post("/api/visual/stories")
    def story_save(x: SaveStory):
        sheet = None if x.story else yaml.safe_load(x.text)
        if not x.story and not isinstance(sheet, dict):
            raise Refused("The sheet is empty")
        with open_db() as c:
            return {"story": saved.save_story(c, x.story or spec.Story.model_validate(sheet), by=by, replaces=x.replaces)}

    @app.post("/api/visual/preview")
    def story_look(x: Look):
        """The story as a reader would see it. Nothing is saved."""
        with open_db() as c:
            body, got = publish.opened(c, x.story)
            return {"story": body, "data": got}

    @app.get("/api/visual/export")
    def visual_export(story: int | None = None, view: int | None = None, private: bool = False):
        if (story is None) == (view is None):
            raise Refused("Name one story or one or more views: --story N, or --view N --view M")
        with open_db() as c, tempfile.TemporaryDirectory() as d:
            x = saved.story(c, story) if story is not None else saved.view(c, view)
            files = publish.write(c, Path(d, "page"), private=private, **({"story": x["story"]} if story is not None else {"views": [x["view"]]}))
            pack = io.BytesIO()
            with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as z:
                for f in files:
                    z.write(f, f.name)
            return attachment(pack.getvalue(), f"{re.sub(r'[^\w -]+', '', x['title'])[:60].strip() or 'page'}.zip", "application/zip")

    @app.post("/api/visual/describe")
    def visual_describe(x: SaveView):
        with open_db() as c:
            return spec.describe(x.view, spec.check(c, x.view))

    @app.post("/api/visual/brief")
    def visual_brief(x: Runs):
        with open_db() as c:
            text, known, all_ = compose.brief(c, x.runs)
            return {"brief": text, "facts": known, "directions": compose.recommend(all_)}

    @app.post("/api/visual/directions")
    def visual_directions(x: Runs):
        with open_db() as c:
            return compose.recommend(compose.facts(c, x.runs)[1])

    @app.post("/api/visual/draft")
    def visual_draft(x: Runs):
        with open_db() as c:
            return {"proposal": compose.save(c, compose.draft(c, x.runs)[0], x.runs, maker=f"gtrdh {__version__}", by=by)}

    @app.post("/api/visual/proposals")
    def proposal_save(x: NewProposal):
        with open_db() as c:
            return {"proposal": compose.save(c, compose.read(x.text), x.runs, maker=x.maker, by=by)}

    @app.get("/api/visual/proposals/{n}")
    def proposal_one(n: int):
        with open_db() as c:
            x = compose.get(c, n)
            faults = compose.review(c, x["proposal"], x["facts"], compose.facts(c, x["runs"])[1])
            return {**x, "proposal": x["proposal"].model_dump(), "sheet": compose.sheet_of(x["proposal"], n), "faults": {"general": [labels.refusal(t) for t in faults["general"]], "sections": [[labels.refusal(t) for t in s] for s in faults["sections"]]}}

    @app.post("/api/visual/proposals/{n}/story")
    def proposal_decide(n: int, x: Decided):
        with open_db() as c:
            return {"story": compose.decide(c, n, x.story, x.decisions, by=by)}

    # ---------- reports and reference ----------
    @app.post("/api/report")
    def report(x: ReportAsk):
        with open_db() as c:
            r = build.build(c, x.sheet, private=x.private)
        if x.format == "view":
            return {**write.as_json(r), "html": write.html(r).split("<body>", 1)[1].rsplit("</body>", 1)[0]}
        if x.format == "md":
            raise Refused("Markdown keeps its pictures in a folder: gtrdh report write FILE --out report.md")
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, f"r.{x.format}")
            write.write(r, out, x.format)
            ending = "tei.xml" if x.format == "tei" else x.format
            return attachment(out.read_bytes(), f"{re.sub(r'[^\w -]+', '', r.title)[:60].strip() or 'report'} {datetime.now():%Y-%m-%d}.{ending}", "application/octet-stream")

    @app.get("/api/bibliography")
    def bibliography():
        path = claims.bibliography()
        out = []
        for key, body in re.findall(r"^@\w+\{([^,]+),\n(.*?)^\}", path.read_text(encoding="utf-8"), re.S | re.M) if path.exists() else []:
            f = {k: v.replace("\\%", "%").replace("\\&", "&") for k, v in re.findall(r"^\s*(\w+) = \{+(.*?)\}+,?$", body, re.M)}
            out.append({"key": key, "title": f.get("title"), "author": f.get("author"), "year": f.get("year"), "where": f.get("journal") or f.get("howpublished") or f.get("publisher"), "url": f.get("url") if str(f.get("url")).startswith("https://") else None, "field": f.get("keywords"), "status": claims.consulted(f.get("note", "")), "note": f.get("note")})
        return out

    @app.get("/api/settings")
    def settings():
        with open_db() as c:
            size, name = c.execute("SELECT pg_size_pretty(pg_database_size(current_database())), current_database()").fetchone()
        return {"by": by, "database": name, "size": size, "store": str(store.root), "own_copies": own_copies, "version": __version__, "profiles": [{"name": p.name, "purpose": p.purpose, "rules": len(p.rules)} for p in profiles.BUILT_IN.values()], "bibliography": str(claims.bibliography())}
    return app


def serve(*, dsn, store, by, port, own_copies, max_upload, token):
    import uvicorn
    print(f"კვლევის გვერდი: http://127.0.0.1:{port}/?key={token}\nგაჩერება: Ctrl+C", flush=True)
    uvicorn.run(create(dsn=dsn, store=store, by=by, token=token, own_copies=own_copies, max_upload=max_upload), host="127.0.0.1", port=port, log_level="warning", access_log=False)
