"""A report from what is already stored. It adds no findings: numbers come from runs, statements from claims, the rest from the sheet a person wrote."""
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from .. import __version__, charts, claims, drawing, labels, study
from ..runs import Refused

SECTIONS = ("საკვლევი კითხვა", "ტექსტის ვინაობა", "წყარო და გამოცემა", "ისტორიული და ენობრივი კონტექსტი", "ანალიზის მეთოდები", "მონაცემთა მომზადება", "შედეგები", "დიაგრამები", "საბუთები", "ინტერპრეტაცია", "შეზღუდვები", "სხვა შესაძლო ახსნა", "ბიბლიოგრაფია", "გამეორებადობა")
FIELDS = {"title", "question", "author", "length", "documents", "runs", "claims", "context", "preprocessing", "interpretation", "limitations", "alternatives", "bibliography"}
CONSULTED = {"full": "წაკითხულია", "part": "წაკითხულია ნაწილობრივ", "abstract": "წაკითხულია მხოლოდ რეზიუმე"}
TEMPLATE = """# A report is put together from stored runs and claims. What you leave empty is named in the report as missing.
title: ''
question: ''
author: ''
length: detailed      # or short
documents: []         # numbers of the texts
runs: []              # numbers of finished analyses
claims: []            # numbers of claims
context: ''           # what is known about the text and its time, with sources
preprocessing: ''     # what was done to the files before import
interpretation: ''    # yours. The program writes none
limitations: []
alternatives: []      # how else the same findings could be explained
bibliography: []      # keys from the bibliography; only what was read
"""


@dataclass(frozen=True)
class Block:
    kind: str                          # text, list, table, figure, quote, heading, missing
    text: str = ""
    rows: tuple = ()                   # list: strings; table: rows of cells
    columns: tuple = ()
    figure: charts.Figure | None = None


@dataclass
class Section:
    number: int
    title: str
    blocks: list[Block] = field(default_factory=list)


@dataclass
class Report:
    title: str
    author: str
    made_on: str
    draft: bool
    notice: str
    missing: list[str]
    sections: list[Section]


def text(s) -> Block:
    return Block("text", " ".join(str(s).split()))


def table(columns: Iterable, rows: Iterable, caption="") -> Block:
    return Block("table", caption, tuple(tuple(r) for r in rows), tuple(columns))


def cell(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "კი" if v else "არა"
    if isinstance(v, (int, float)):
        return charts.num(v)
    if isinstance(v, dict):
        return "; ".join(f"{labels.COLUMNS.get(k, labels.value(k))} {cell(x)}" for k, x in list(v.items())[:6]) + (" …" if len(v) > 6 else "")
    if isinstance(v, (list, tuple)):
        return ", ".join(cell(x) for x in v[:8]) + (" …" if len(v) > 8 else "")
    return str(labels.value(v))


def _fitting(columns, rows, caption) -> Block:
    """A page holds eight columns. A wide table with few rows is turned; otherwise the columns left out are named."""
    if len(columns) <= 8:
        return table(columns, rows, caption)
    if len(rows) <= 7:
        return table((columns[0], *(r[0] for r in rows)), zip(columns[1:], *(r[1:] for r in rows)), caption)
    return table(columns[:8], [r[:8] for r in rows], f"{caption}. სხვა სვეტები სრულ შედეგშია: {', '.join(columns[8:])}")


def _check(sheet):
    if extra := set(sheet) - FIELDS:
        raise Refused(f"unknown fields: {', '.join(sorted(extra))}. Known: {', '.join(sorted(FIELDS))}")
    for f in ("title", "question"):
        if not str(sheet.get(f) or "").strip():
            raise Refused(f"A report needs a {f}")
    if sheet.get("length", "detailed") not in ("short", "detailed"):
        raise Refused("length is short or detailed")
    if not (sheet.get("documents") or sheet.get("runs")):
        raise Refused("Name documents or runs: a report without data has nothing to report")


def _documents(conn, ids):
    out = []
    for d in ids:
        row = conn.execute("SELECT d.title, x.basis, x.licence, x.may_export_derived, x.may_show_full, x.snippet_chars FROM document d JOIN rights_record x ON x.id=d.rights_id WHERE d.id=%s", (d,)).fetchone()
        if row is None:
            raise Refused(f"There is no document {d}")
        meta = {}
        for prop, status, value, certainty, source, a, b in conn.execute("SELECT property, value->>'status', value->'value', certainty, source_note, date_from, date_to FROM document_metadata WHERE subject_id=%s ORDER BY id", (d,)):
            meta.setdefault(prop, []).append({"status": status, "value": value, "certainty": certainty, "source": source, "from": a, "to": b})
        files = conn.execute("SELECT v.version_no, f.sha256, f.original_name FROM document_version v JOIN source_file f ON f.id=v.source_file_id WHERE v.document_id=%s ORDER BY 1", (d,)).fetchall()
        out.append({"id": d, **dict(zip(("title", "basis", "licence", "derived", "full", "snippet"), row)), "meta": meta, "files": files})
    return out


def _said(doc, prop) -> str:
    """Latest statement, with its certainty. 'Unknown' and 'nobody looked' are different things."""
    rows = doc["meta"].get(prop)
    if not rows:
        return "არ შემოწმებულა"
    if rows[-1]["status"] == "disputed":
        return "სადავო: " + " / ".join(str(r["value"]) for r in rows if r["status"] == "disputed" and r["value"] is not None)
    r = rows[-1]
    if r["value"] is None:
        return labels.value(r["status"])
    span = f" ({r['from']} – {r['to']})" if r["from"] is not None or r["to"] is not None else ""
    return f"{labels.value(r['value'])}{span}" + ("" if r["status"] == "known" else f" ({labels.value(r['certainty'])})")


def reference(key: str, bib=None) -> tuple[str, str]:
    """The entry as text and how far it was read. A source nobody read is refused."""
    path = Path(bib or claims.bibliography())
    entry = re.search(rf"^@\w+\{{{re.escape(key)},\n(.*?)^\}}", path.read_text(encoding="utf-8"), re.S | re.M) if path.exists() else None
    if entry is None:
        raise Refused(f"'{key}' is not in the bibliography {path.name}")
    get = lambda f: (re.search(rf"^\s*{f} = \{{+(.*?)\}}+,?$", entry[1], re.M) or [None, ""])[1].replace("\\%", "%").replace("\\&", "&").replace("--", "–")
    status = claims.consulted(get("note"))
    if status == "metadata_only":
        raise Refused(f"'{key}' was not consulted, so it cannot be cited. Read it first")
    where = ", ".join(x for x in (get("journal") or get("howpublished"), get("volume") and f"{get('volume')}" + (f"({get('number')})" if get("number") else ""), get("pages"), get("publisher")) if x)
    return f"{get('author')} ({get('year')}). {get('title')}. {where}{'. ' if where else ''}{get('url')}".strip(), CONSULTED[status]


def _layers(conn, run_ids, docs):
    """What the numbers were counted on: layer, rules, period."""
    if run_ids:
        rows = conn.execute("""SELECT DISTINCT d.id, d.title, r.layer::text, r.variant, z.rules, z.rules_version, z.stage FROM analysis_run a CROSS JOIN LATERAL jsonb_array_elements(a.parameters->'targets') t JOIN tokenization z ON z.id=(t->>0)::bigint
            JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id WHERE a.id = ANY(%s) ORDER BY d.id""", (run_ids,)).fetchall()
    else:
        rows = conn.execute("SELECT d.id, d.title, r.layer::text, r.variant, z.rules, z.rules_version, z.stage FROM tokenization z JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id WHERE d.id = ANY(%s) ORDER BY d.id, z.id", ([d["id"] for d in docs],)).fetchall()
    return rows


def build(conn, sheet: dict, *, private=False, bib=None) -> Report:
    _check(sheet)
    detailed, runs, missing = sheet.get("length", "detailed") == "detailed", [], []
    for n in sheet.get("runs") or []:
        r = study.show_run(conn, n)
        if r["status"] != "succeeded" or r["method"] not in study.ANALYSES:
            raise Refused(f"Run {n} is not a finished analysis")
        runs.append(r)
    said = [claims.show(conn, n) for n in sheet.get("claims") or []]
    used = [r[0] for r in conn.execute("SELECT DISTINCT v.document_id FROM run_input i JOIN representation r ON r.id=i.representation_id JOIN document_version v ON v.id=r.document_version_id WHERE i.run_id = ANY(%s) ORDER BY 1", ([r["run"] for r in runs],))]
    docs = _documents(conn, dict.fromkeys([*(sheet.get("documents") or []), *used, *(e["document"] for c in said for e in c["evidence"] if e.get("document"))]))
    closed = [d["id"] for d in docs if not d["derived"]]
    if closed and not private:
        raise Refused(f"The rights record does not allow numbers from document(s) {', '.join(map(str, closed[:20]))} to leave the program. For your own use only: --private")
    s = {i: Section(i, t) for i, t in enumerate(SECTIONS, 1)}

    def put(i, *blocks):
        s[i].blocks += blocks

    def own(i, name, key):
        """What only a person can write."""
        v = sheet.get(key)
        if v:
            put(i, *([Block("list", rows=tuple(map(str, v)))] if isinstance(v, list) else [text(p) for p in re.split(r"\n\s*\n", str(v).strip())]))
        elif not s[i].blocks or key in ("context", "interpretation"):
            missing.append(name)
            put(i, Block("missing", f"{name} არ არის შევსებული. ეს ნაწილი მკვლევარმა უნდა დაწეროს."))

    put(1, text(sheet["question"]))
    some = docs if detailed else docs[:12]
    put(2, table(("№", "სათაური", "ავტორი", "ჟანრი"), [(str(d["id"]), d["title"], _said(d, "author"), _said(d, "genre")) for d in some], f"სულ {len(docs)} ტექსტი" + (f", ნაჩვენებია {len(some)}" if len(some) < len(docs) else "")))
    put(3, table(("№", "გამოცემა", "წყაროს მისამართი", "ლიცენზია", "ცნობილი ხარვეზები"), [(str(d["id"]), _said(d, "edition"), _said(d, "source_url"), d["licence"] or _said(d, "license"), _said(d, "text_quality")) for d in some]))
    if vague := [d for d in docs if not any(r["value"] for r in d["meta"].get("edition", []))]:
        put(3, text(f"{len(vague)} ტექსტის გამოცემა ცნობილი არ არის. ამიტომ მათი მართლწერა და პუნქტუაცია ავტორისა ან ხელნაწერისა ვერ ჩაითვლება."))
    put(4, table(("№", "ენის პერიოდი", "შექმნის თარიღი", "ორიგინალი თუ თარგმანი"), [(str(d["id"]), _said(d, "historical_period"), _said(d, "composition_date"), _said(d, "original_or_translation")) for d in some]))
    own(4, "ისტორიული კონტექსტი", "context")
    for r in runs:
        m = labels.METHODS[r["method"]]
        settings = "; ".join(f"{labels.SETTINGS.get(k, k)}: {cell(v)}" for k, v in r["parameters"]["settings"].items() if v not in ("", None))
        put(5, Block("heading", f"{m.name} (შედეგი №{r['run']})"), text(f"{m.question} მეთოდის მდგომარეობა: {labels.value(r['maturity'])}, ვერსია {r['method_version']}."), *([text(f"პარამეტრები: {settings}.")] if settings else []))
    if not runs:
        put(5, text("ანალიზი არ არის დართული."))
    layers = _layers(conn, [r["run"] for r in runs], docs)
    put(6, table(("№", "სათაური", "ტექსტის ფენა", "სიტყვებად დაყოფის წესი", "პერიოდი"), [(str(a), b, f"{labels.value(c)}, {v}", f"{z} {zv}", labels.value(st)) for a, b, c, v, z, zv, st in (layers if detailed else layers[:12])]))
    put(6, text("წყაროს ტექსტი არ შეცვლილა. ყოველი გამარტივებული ფენა ცალკე ინახება და მისი ადგილები წყაროს ადგილებთან არის დაკავშირებული."))
    if sheet.get("preprocessing"):
        own(6, "მომზადება", "preprocessing")
    limit = 25 if detailed else 8
    for r in runs:
        res = r["results"]
        put(7, Block("heading", f"{labels.METHODS[r['method']].name} (შედეგი №{r['run']})"))
        if facts := labels.facts(res["facts"]):
            put(7, table(("", "მნიშვნელობა"), [(k, cell(v)) for k, v in facts]))
        tables = [(k, v) for k, v in res.items() if k != "facts" and v]
        for k, rows in tables if detailed else tables[:1]:
            cols = [c for c in dict.fromkeys(c for x in rows[:limit] for c in x) if c not in ("places", "letters", "punctuation", "forms", "labels", "signals", "clause", "what")]
            put(7, _fitting([labels.COLUMNS.get(c, c) for c in cols], [[cell(x.get(c)) for c in cols] for x in rows[:limit]], f"{labels.TABLES.get(k, k)}: {len(rows)} სტრიქონი" + (f", ნაჩვენებია პირველი {limit}" if len(rows) > limit else "")))
        figs = drawing.of_run(conn, r["run"])
        put(8, *(Block("figure", f.note, figure=f) for f in (figs if detailed else figs[:1])))
    if not runs:
        put(7, text("გაზომვები არ არის დართული."))
    if not s[8].blocks:
        put(8, text("ამ მონაცემებს დიაგრამა არ აქვს."))
    for c in said:
        put(9, Block("heading", f"მტკიცება №{c['id']}: {c['statement']}"))
        for e in c["evidence"]:
            stance = labels.value(e["stance"])
            if e["kind"] == "text_span":
                put(9, Block("quote", e["quote"] or "უფლებების ჩანაწერი ციტირებას არ უშვებს.", (f"{stance}: ტექსტი №{e['document']}, ადგილი {e['place'][0]}–{e['place'][1]}",)))
            elif e["kind"] == "run_result":
                put(9, text(f"{stance}: შედეგი №{e['run']}, {labels.TABLES.get(e['result'], 'საერთო მაჩვენებლები')}{', ' + e['locator'] if e['locator'] else ''}."))
            else:
                put(9, text(f"{stance}: {reference(e['publication'], bib)[0]}, {e['locator']}."))
        by = "; ".join(f"{x['by']}, {x['at']:%Y-%m-%d}: {labels.value(x['decision'])}{', ' + x['note'] if x['note'] else ''}" for x in c["reviews"])
        put(10, text(f"{c['statement']} ({labels.ORIGINS[c['origin'][0]]}; {labels.value(c['status'])}{'; ' + by if by else ''})."))
        if c["limitations"]:
            put(11, text(f"მტკიცება №{c['id']}: {c['limitations']}"))
        if c["alternatives"]:
            put(12, text(f"მტკიცება №{c['id']}: {c['alternatives']}"))
        if c["status"] != "confirmed":
            missing.append(f"მტკიცება №{c['id']} ადამიანს არ დაუდასტურებია")
    if not said:
        put(9, text("მტკიცება ტექსტის ადგილებით არ არის დართული. შედეგების ადგილები შესაბამის ცხრილებშია."))
    own(10, "ინტერპრეტაცია", "interpretation")
    for r in runs:
        m = labels.METHODS[r["method"]]
        put(11, Block("heading", f"{m.name} (შედეგი №{r['run']})"), Block("list", rows=(m.limits, *map(labels.warning, r["parameters"].get("warnings") or []))))
    if sheet.get("limitations"):
        own(11, "შეზღუდვები", "limitations")
    if any(r["method"] == "authorship" for r in runs):
        put(12, text("სტილის მსგავსებას სხვა მიზეზიც შეიძლება ჰქონდეს: ერთი ჟანრი, თემა ან დრო, ერთი რედაქტორი ან გადამწერი, მთარგმნელის ან სკოლის მანერა, მიბაძვა, ან ავტორი, რომელიც სიაში არ არის."))
    own(12, "სხვა შესაძლო ახსნა", "alternatives")
    keys = dict.fromkeys([*(sheet.get("bibliography") or []), *(e["publication"] for c in said for e in c["evidence"] if e.get("publication"))])
    put(13, Block("list", rows=tuple(f"{a} [{b}]" for a, b in (reference(k, bib) for k in keys))) if keys else text("სამეცნიერო ლიტერატურა არ არის დართული."))
    put(14, table(("ტექსტი №", "ვერსია", "ფაილის SHA-256"), [(str(d["id"]), str(v), sha) for d in some for v, sha, _ in d["files"]]))
    for r in runs:
        env = ", ".join(f"{k} {v}" for k, v in r["environment"].items())
        put(14, text(f"შედეგი №{r['run']}: {r['method']} {r['method_version']}, {r['started']:%Y-%m-%d %H:%M} UTC, შემთხვევითობის რიცხვი {r['seed']}, {env}. შემსრულებელი: {r['by']}. გამეორება: gtrdh run repeat {r['run']}"))
    models = [c for c in said if c["ai_assisted"]]
    put(14, text(f"ანგარიში ააწყო პროგრამამ gtrdh {__version__}. " + (f"ენობრივი მოდელის შეთავაზებულია მტკიცებები: {', '.join('№' + str(c['id']) for c in models)}." if models else "ენობრივი მოდელის შეთავაზებული მტკიცება ანგარიშში არ არის.")))
    notice = f"პირადი ეგზემპლარი. {len(closed)} ტექსტის უფლებების ჩანაწერი მონაცემთა გაცემას არ უშვებს, ამიტომ ანგარიში სხვას არ გადასცეთ და არ გამოაქვეყნოთ." if closed else ""
    return Report(sheet["title"], str(sheet.get("author") or ""), str(date.today()), bool(missing), notice, missing, list(s.values()))


def read(path) -> dict:
    sheet = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(sheet, dict):
        raise Refused("The file does not hold a report sheet. See: gtrdh report template")
    return sheet
