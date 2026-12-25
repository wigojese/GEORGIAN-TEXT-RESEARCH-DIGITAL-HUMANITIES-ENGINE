"""Command line. Exit codes: 0 done, 1 a check found something, 2 refused or wrong use."""
import argparse
import json
import os
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import psycopg
import yaml
from pydantic import TypeAdapter, ValidationError

from . import __version__, db, guard, importer, metadata, preprocess, provenance, study
from .ingestion import ImportRefused, extract
from .preprocessing import evaluate, profiles, tokenize
from .runs import Refused
from .store import FileStore, StoreError
from .text import script_profile


def store() -> FileStore:
    """Outside the repository by default, because the repository is public."""
    return FileStore(os.environ.get("GTRDH_STORE") or Path.home() / ".local/share/gtrdh/store")


def emit(data, as_json, lines):
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str) if as_json else "\n".join(lines))


def options(a):
    return {"encoding": a.encoding, "text_field": a.text_field, "legacy": a.legacy_acadnusx, "section": a.section}


def problem_line(p):
    where = f" at {p['start']}" if p.get("start") is not None else ""
    return f"  [{p['severity']}] {p['code']} x{p['count']}{where}{' page ' + p['page'] if p.get('page') else ''}: {p['message']}"


def cmd_inspect(a):
    x = extract(a.file, **options(a))
    d = {"file": str(a.file), "reader": x.kind, "layers": [{"layer": l.layer, "variant": l.variant, "characters": len(l.text)} for l in x.layers],
         "scripts": dict(script_profile(x.main.text)) if x.layers else {}, "marks": dict(Counter(m.kind for m in x.main.marks)) if x.layers else {},
         "headings": [{"number": i, "level": int(m.label), "title": x.main.text[m.start:m.end]} for i, m in enumerate([m for m in x.main.marks if m.kind == "heading"], 1)] if x.layers else [],
         "metadata_hints": x.hints, "problems": [asdict(p) for p in x.problems]}
    lines = [f"{a.file}: read as {x.kind}"] + [f"  layer {l['layer']}/{l['variant']}: {l['characters']} characters" for l in d["layers"]]
    lines += [f"  letters by script: {d['scripts']}", f"  structure: {d['marks']}", f"  metadata in the file (not accepted yet): {d['metadata_hints']}"] + [f"  #{h['number']} {'  ' * (h['level'] - 1)}{h['title']}" for h in d["headings"]] + [problem_line(p) for p in d["problems"]]
    emit(d, a.json, lines)


def cmd_import(a):
    record = metadata.load(a.record) if a.record else None
    with db.connect() as c:
        r = importer.import_file(c, store(), a.file, record, by=a.by, document_id=a.document, change_note=a.note, retrieved_from=a.source_url, **options(a))
    emit(asdict(r), a.json, [f"Document {r.document_id}, version {r.version_no}, run {r.run_id}. Problems noted: {r.problems}. See: gtrdh show {r.document_id}"])


def cmd_db(a):
    with db.connect() as c:
        done = db.migrate(c)
    print("Applied: " + ", ".join(done) if done else "The database is up to date")


def cmd_list(a):
    with db.connect() as c:
        rows = c.execute("SELECT d.id, d.title, count(v.id), max(v.created_at)::date FROM document d LEFT JOIN document_version v ON v.document_id=d.id GROUP BY d.id ORDER BY d.id").fetchall()
    emit([{"id": i, "title": t, "versions": n, "imported": d} for i, t, n, d in rows], a.json, [f"{i}\t{t}\t{n} version(s)\t{d}" for i, t, n, d in rows] or ["No documents"])


def cmd_show(a):
    with db.connect() as c:
        row = c.execute("SELECT d.title, to_jsonb(r) - 'id' FROM document d JOIN rights_record r ON r.id=d.rights_id WHERE d.id=%s", (a.document,)).fetchone()
        if row is None:
            raise ImportRefused(f"There is no document {a.document}")
        meta = c.execute("SELECT property, value->>'status', value->'value', certainty, source_note, date_from, date_to FROM document_metadata WHERE subject_id=%s ORDER BY id", (a.document,)).fetchall()
        layers = c.execute("SELECT v.version_no, r.id, r.layer::text, r.variant, length(r.body), f.sha256 FROM document_version v JOIN source_file f ON f.id=v.source_file_id LEFT JOIN representation r ON r.document_version_id=v.id WHERE v.document_id=%s ORDER BY 1, 2", (a.document,)).fetchall()
        divided = c.execute("SELECT z.id, r.layer::text, r.variant, z.rules, z.stage, (SELECT count(*) FROM token t WHERE t.tokenization_id=z.id AND t.kind='word'), (SELECT json_agg(json_build_object('id', a.id, 'lemmas_by', a.lemma_convention, 'origin', a.origin, 'draft', a.is_draft) ORDER BY a.id) FROM annotation_set a WHERE a.tokenization_id=z.id)"
                            " FROM tokenization z JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s ORDER BY z.id", (a.document,)).fetchall()
        problems = c.execute("SELECT v.version_no, p.severity, p.code, p.cases, p.message, p.start_pos, p.page FROM import_problem p JOIN document_version v ON v.run_id=p.run_id WHERE v.document_id=%s ORDER BY p.id", (a.document,)).fetchall()
    d = {"id": a.document, "title": row[0], "rights": row[1], "metadata": [dict(zip(("field", "status", "value", "certainty", "source", "from", "to"), m)) for m in meta],
         "layers": [dict(zip(("version", "representation_id", "layer", "variant", "characters", "file_sha256"), l)) for l in layers],
         "word_divisions": [dict(zip(("id", "layer", "variant", "rules", "period", "words", "analyses"), z)) for z in divided],
         "problems": [dict(zip(("version", "severity", "code", "count", "message", "start", "page"), p)) for p in problems]}
    recorded = {m["field"] for m in d["metadata"]}
    d["fields_not_looked_at"] = [f for f in metadata.FIELDS if f not in recorded]
    lines = [f"Document {a.document}: {row[0]}", "Rights: " + ", ".join(f"{k}={v}" for k, v in row[1].items() if v not in (None, False, 0)), "Metadata:"]
    for m in d["metadata"]:
        span = f" [{m['from']} to {m['to']}]" if m["from"] is not None or m["to"] is not None else ""
        lines.append(f"  {m['field']}: {m['value'] if m['value'] is not None else '-'}{span} ({m['status']}, {m['certainty']}; source: {m['source'] or '-'})")
    lines += ["  not looked at: " + ", ".join(d["fields_not_looked_at"]), "Layers:"] + [f"  version {l['version']}: {l['layer']}/{l['variant']}, {l['characters']} characters, id {l['representation_id']}" for l in d["layers"]]
    lines += ["Words and sentences:"] + ([f"  {z['layer']}/{z['variant']}: {z['words']} words by {z['rules']} ({z['period']}), id {z['id']}; analyses: {', '.join(x['lemmas_by'] + (' (draft)' if x['draft'] else '') for x in z['analyses'] or []) or 'none'}" for z in d["word_divisions"]] or ["  not divided yet"])
    emit(d, a.json, lines + ["Problems:"] + ([problem_line(p) for p in d["problems"]] or ["  none noted"]))


def cmd_text(a):
    with db.connect() as c:
        row = c.execute("""SELECT r.body, x.may_show_full, x.snippet_chars FROM representation r JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id JOIN rights_record x ON x.id=d.rights_id
            WHERE d.id=%s AND r.layer::text=%s AND r.variant=coalesce(%s, r.variant) AND (%s::text IS NOT NULL OR r.variant<>'as_encoded') ORDER BY v.version_no DESC, r.id DESC LIMIT 1""", (a.document, a.layer, a.variant, a.variant)).fetchone()
    if row is None:
        raise ImportRefused("There is no such text layer")
    body, full, snippet = row
    start, end = a.start or 0, len(body) if a.end is None else a.end
    if not 0 <= start <= end <= len(body):
        raise ImportRefused(f"The text has positions 0 to {len(body)}")
    if not full and end - start > snippet:
        raise ImportRefused(f"The rights record allows passages of up to {snippet} characters, not {end - start}")
    sys.stdout.write(body[start:end] + "\n")


def cmd_original(a):
    with db.connect() as c:
        row = c.execute("SELECT f.sha256 FROM document_version v JOIN source_file f ON f.id=v.source_file_id WHERE v.document_id=%s AND v.version_no=coalesce(%s, v.version_no) ORDER BY v.version_no DESC LIMIT 1", (a.document, a.version)).fetchone()
    if row is None:
        raise ImportRefused("There is no such document version")
    data = store().read(row[0])
    with open(a.out, "xb") as f:
        f.write(data)
    print(f"Wrote {len(data)} bytes, SHA-256 {row[0]}")


def cmd_metadata(a):
    if a.action == "template":
        sys.stdout.write(metadata.template())
        return
    fields = yaml.safe_load(Path(a.file).read_text(encoding="utf-8"))
    fields = TypeAdapter(dict[str, metadata.MetaField]).validate_python(fields.get("metadata", fields))
    metadata.check_fields(fields)
    with db.connect() as c:
        importer.set_metadata(c, a.document, fields, by=a.by)
    print(f"Recorded {len(fields)} field(s) for document {a.document}. Earlier statements were kept")


def cmd_provenance(a):
    with db.connect() as c:
        print(json.dumps(provenance.export(c, a.document), ensure_ascii=False, indent=2))


def cmd_verify(a):
    with db.connect() as c:
        found = importer.verify(c, store())
    print("\n".join(found) if found else "All files and texts match their fingerprints")
    return 1 if found else 0


def cmd_profiles(a):
    print("\n".join(f"{p.name} (version {p.version}, layer {p.layer}, for {', '.join(p.stages)}): {p.purpose}\n" + "\n".join(f"  {r.id}: {r.note}" for r in p.rules) for p in profiles.BUILT_IN.values()))


def cmd_normalize(a):
    with db.connect() as c:
        r = preprocess.normalize_document(c, a.document, a.profile, by=a.by, layer=a.layer, variant=a.variant)
    emit(asdict(r), a.json, [f"New layer {r.variant} from the {r.source_layer} layer, run {r.run_id}. The source layer is unchanged"] + ([f"  {x['rule']}: {x['count']}" for x in r.changes] or ["  nothing needed changing"]) + [problem_line(asdict(p)) for p in r.problems])


def cmd_compare(a):
    with db.connect() as c:
        r = preprocess.compare_layers(c, a.document, layer=a.layer, variant=a.variant, limit=a.limit)
    emit(r, a.json, [f"{r['layer']}, made from {r['made_from']}: {r['total']} place(s) differ, {len(r['changes'])} shown"] + [f"  {x['original_place'][0]}\t{x['original'] if x['original'] is not None else '(not shown)'}\t{x['normalized'] if x['normalized'] is not None else ''}\t{x['rule']}" for x in r["changes"]])


def cmd_tokenize(a):
    with db.connect() as c:
        r = preprocess.tokenize_document(c, a.document, a.period, by=a.by, layer=a.layer, variant=a.variant, colon_ends=a.colon_ends)
    emit(asdict(r), a.json, [f"{r.words} words and {r.sentences} sentences on layer {r.layer}, run {r.run_id}"])


def cmd_borders(a):
    r = evaluate.evaluate(a.file.read_text(encoding="utf-8"), a.period, join_split_words=a.join_split_words, colon_ends=a.colon_ends)
    f = lambda v: "-" if v is None else f"{v:.4f}"
    emit(r, a.json, [f"{k}: precision {f(r[k]['precision'])}, recall {f(r[k]['recall'])}, F1 {f(r[k]['f1'])}, {r[k]['gold']} in the treebank" for k in ("tokens", "words", "sentences")])


def cmd_annotate(a):
    with db.connect() as c:
        if a.treebank:
            if not a.period:
                raise Refused("Give the period of the treebank: --period old|middle|new|modern")
            r = preprocess.annotate_from_treebank(c, store(), a.document, a.period, convention=a.convention, by=a.by, join_split_words=a.join_split_words)
        elif a.forms:
            r = preprocess.annotate_attested(c, a.document, a.forms, convention=a.convention, by=a.by, guess=not a.no_guess)
        else:
            r = preprocess.annotate_udpipe(c, a.document, a.udpipe, convention=a.convention, by=a.by)
    emit(asdict(r), a.json, [f"{r.words} words, {r.without_reading} without a reading, run {r.run_id}. {r.details}"] + ([] if a.treebank else ["These readings are a draft until a person checks them"]))


def cmd_corpus(a):
    with db.connect() as c:
        if a.action == "create":
            study.corpus_create(c, a.name, purpose=a.purpose, sampling_frame=a.frame)
            print(f"Corpus {a.name}, version 1, is open")
        elif a.action == "add":
            labels = pairs(a.label)
            for d in a.documents:
                study.corpus_add(c, a.name, d, role=a.role, labels=labels, layer=a.layer, variant=a.variant)
            print(f"Added {len(a.documents)} text(s) to {a.name}")
        elif a.action == "freeze":
            print(json.dumps(study.corpus_freeze(c, a.name), ensure_ascii=False, indent=2))
        elif a.action == "new-version":
            print(f"{a.name}, version {study.corpus_new_version(c, a.name)}, is open")
        else:
            vid, version, frozen = study.corpus_version(c, a.name, a.corpus_version)
            members = study.corpus_members(c, vid)
            emit({"name": a.name, "version": version, "frozen": frozen, "texts": members}, a.json, [f"{a.name}, version {version}, {'frozen ' + str(frozen.date()) if frozen else 'open'}"]
                 + [f"  {m['document']}\t{m['title']}\t{m['words']} words\t{m['role']}\t{', '.join(f'{k}={v}' for k, v in (m['labels'] or {}).items())}" for m in members])


def pairs(items) -> dict:
    out = {}
    for x in items or []:
        k, eq, v = x.partition("=")
        if not eq or not k:
            raise Refused(f"Write name=value, not '{x}'")
        out[k] = v
    return out


def cell(v):
    if isinstance(v, float):
        return f"{v:.4g}"
    if isinstance(v, (dict, list)):
        s = json.dumps(v, ensure_ascii=False, default=str)
        return s if len(s) <= 160 else s[:157] + "..."
    return "-" if v is None else str(v)


def cmd_methods(a):
    print("\n".join(f"{c}: {x.method.name} ({x.method.maturity}). {x.method.question}\n  settings: {', '.join(f'{k}={v}' for k, v in x.defaults.items())}\n  limits: {x.method.card['limits']}" for c, x in study.ANALYSES.items()))


def cmd_analyse(a):
    with db.connect() as c:
        r = study.analyse(c, a.method, by=a.by, documents=a.documents, corpus=a.corpus, version=a.corpus_version, disputed=a.disputed, params=pairs(a.set), seed=a.seed)
        if a.csv:
            study.export_csv(c, r.run_id, a.csv)
    lines = [f"Run {r.run_id}"] + [f"{k}: {cell(v)}" for k, v in r.facts.items()]
    for name, rows in r.tables.items():
        lines += ["", f"{name}: {len(rows)} row(s)" + (f", first {a.limit}. All: gtrdh run show {r.run_id}" if len(rows) > a.limit else "")]
        if rows:
            head = list(dict.fromkeys(k for x in rows for k in x))
            lines += ["\t".join(head)] + ["\t".join(cell(x.get(k)) for k in head) for x in rows[:a.limit]]
    emit({"run_id": r.run_id, "facts": r.facts, "tables": r.tables, "warnings": r.warnings}, a.json, lines + ([""] + ["Note: " + w for w in r.warnings] if r.warnings else []))


def cmd_concordance(a):
    with db.connect() as c:
        r = study.concordance(c, a.word, documents=a.documents, corpus=a.corpus, version=a.corpus_version, context=a.context, any_spelling=a.any_spelling, starts_with=a.starts_with, lemma=a.lemma, division=a.division, limit=a.limit)
    one = lambda s: " ".join((s or "").split())
    emit(r, a.json, [f"{r['total']} place(s), {len(r['lines'])} shown"] + [f"{x['document']}:{x['place'][0]}\t{one(x['left']):>60}  [{x['match'] if x['match'] is not None else 'not shown'}]  {one(x['right'])}" for x in r["lines"]] + ([r["note"]] if r["note"] else []))


def cmd_run(a):
    with db.connect() as c:
        if a.action == "show":
            print(json.dumps(study.show_run(c, a.run), ensure_ascii=False, indent=2, default=str))
        else:
            r = study.repeat(c, a.run, by=a.by)
            print(f"Run {r.run_id} repeats run {a.run}: " + ("the same numbers" if r.same else "the numbers DIFFER"))
            return 0 if r.same else 1


def cmd_guard(a):
    return guard.main(["--staged"] if a.staged else [])


def parser():
    p = argparse.ArgumentParser(prog="gtrdh", description="Georgian Text Research & Digital Humanities Engine")
    p.add_argument("--version", action="version", version=__version__)
    s = p.add_subparsers(dest="command", required=True)

    def add(name, fn, help, *args):
        q = s.add_parser(name, help=help)
        q.set_defaults(fn=fn)
        for names, kw in args:
            q.add_argument(*names, **kw)
        return q
    js = (("--json",), {"action": "store_true", "help": "machine-readable output"})
    doc = (("document",), {"type": int})
    file = (("file",), {"type": Path})
    by = (("--by",), {"required": not os.environ.get("GTRDH_BY"), "default": os.environ.get("GTRDH_BY"), "help": "who does this. Default: the variable GTRDH_BY"})
    reading = [(("--encoding",), {"help": "for text files that are not UTF-8"}), (("--text-field",), {"help": "column or key that holds the text"}),
               (("--legacy-acadnusx",), {"action": "store_true", "help": "you confirm that this text file is Georgian in the AcadNusx encoding"}),
               (("--section",), {"help": "one work of a Markdown collection: its heading, or its number as #3"})]
    add("inspect", cmd_inspect, "read a file and report, without a database and without saving", file, js, *reading)
    add("import", cmd_import, "import a file with its metadata and rights", file, (("--record",), {"type": Path, "help": "YAML record, see: gtrdh metadata template"}), (("--document",), {"type": int, "help": "add a new version to this document"}),
        (("--note",), {"help": "what changed in this version"}), (("--source-url",), {"help": "where the file was downloaded"}), by, js, *reading)
    add("db", cmd_db, "database", (("action",), {"choices": ["migrate"]}))
    add("list", cmd_list, "documents", js)
    add("show", cmd_show, "metadata, rights, layers and problems of a document", doc, js)
    add("text", cmd_text, "a text or passage, as far as its rights allow", doc, (("--layer",), {"default": "diplomatic", "choices": ["diplomatic", "corrected", "normalized", "analytical"]}), (("--variant",), {}), (("--start",), {"type": int}), (("--end",), {"type": int}))
    add("original", cmd_original, "write the original file back", doc, (("--out",), {"required": True, "type": Path}), (("--version-no",), {"type": int, "dest": "version"}))
    m = s.add_parser("metadata", help="metadata form and new statements").add_subparsers(dest="action", required=True)
    m.add_parser("template", help="print an empty record").set_defaults(fn=cmd_metadata)
    q = m.add_parser("set", help="record new statements about a document")
    q.add_argument("document", type=int)
    q.add_argument("file", type=Path)
    q.add_argument(*by[0], **by[1])
    q.set_defaults(fn=cmd_metadata)
    layer, variant = (("--layer",), {"choices": ["diplomatic", "corrected", "normalized", "analytical"]}), (("--variant",), {})
    period, join, colon = (("--period",), {"choices": list(tokenize.RULES), "required": True}), (("--join-split-words",), {"action": "store_true", "help": "the treebank splits endings from words"}), (("--colon-ends",), {"action": "store_true", "help": "a colon ends a sentence"})
    add("profiles", cmd_profiles, "normalization profiles and their rules")
    add("normalize", cmd_normalize, "add a normalized layer; the source stays as it is", doc, (("--profile",), {"required": True, "help": "a built-in name or a YAML file"}), layer, variant, by, js)
    add("compare", cmd_compare, "where a normalized layer differs from its source", doc, layer, variant, (("--limit",), {"type": int, "default": 200}), js)
    add("tokenize", cmd_tokenize, "divide a text into words and sentences", doc, period, layer, variant, colon, by, js)
    add("borders", cmd_borders, "compare our word and sentence borders with a treebank file", file, period, join, colon, js)
    q = add("annotate", cmd_annotate, "lemmas, parts of speech and features", doc, (("--convention",), {"required": True, "help": "whose dictionary forms, e.g. UD_Old_Georgian-GLC"}), (("--period",), {"choices": list(tokenize.RULES)}), join,
            (("--no-guess",), {"action": "store_true", "help": "with --forms: only words that occur in the treebank"}), by, js)
    g = q.add_mutually_exclusive_group(required=True)
    g.add_argument("--treebank", action="store_true", help="the document itself is a treebank")
    g.add_argument("--forms", nargs="+", type=Path, help="treebank files to take readings from")
    g.add_argument("--udpipe", metavar="MODEL", help="send the text to the UDPipe web service; its rights record must allow this")
    m = s.add_parser("corpus", help="collections of texts for comparison").add_subparsers(dest="action", required=True)
    for action, help_, *args in (("create", "open a new corpus", (("--purpose",), {"required": True}), (("--frame",), {"required": True, "help": "what the texts were chosen from and how"})),
                                 ("add", "add texts", (("documents",), {"type": int, "nargs": "+"}), (("--label",), {"action": "append", "help": "author=..., work=..., genre=..., period=..."}), (("--role",), {"default": "reference"}), layer, variant),
                                 ("freeze", "close this version; analyses need this"), ("new-version", "open a copy for changes"), ("show", "texts and labels", (("--corpus-version",), {}), js)):
        q = m.add_parser(action, help=help_)
        q.add_argument("name")
        q.set_defaults(fn=cmd_corpus)
        for names, kw in args:
            q.add_argument(*names, **kw)
    where = [(("--documents",), {"type": int, "nargs": "+"}), (("--corpus",), {}), (("--corpus-version",), {})]
    add("methods", cmd_methods, "analyses, their settings and limits")
    add("analyse", cmd_analyse, "count, compare, test; every analysis is recorded", (("method",), {"choices": list(study.ANALYSES)}), *where, (("--disputed",), {"type": int, "help": "document to compare with the corpus"}), (("--set",), {"action": "append", "metavar": "NAME=VALUE"}),
        (("--seed",), {"type": int, "default": 20261225}), (("--limit",), {"type": int, "default": 30, "help": "rows to print"}), (("--csv",), {"type": Path, "help": "also write the first table to a new file"}), by, js)
    add("concordance", cmd_concordance, "a word in its places", (("word",), {}), *where, (("--context",), {"type": int, "default": 8, "help": "words on each side"}), (("--any-spelling",), {"action": "store_true", "help": "also old spellings of the same word"}), (("--starts-with",), {"action": "store_true"}),
        (("--lemma",), {"action": "store_true"}), (("--division",), {"type": int, "default": 0}), (("--limit",), {"type": int, "default": 100}), js)
    m = s.add_parser("run", help="recorded analyses").add_subparsers(dest="action", required=True)
    for action, extra in (("show", []), ("repeat", [by])):
        q = m.add_parser(action)
        q.add_argument("run", type=int)
        q.set_defaults(fn=cmd_run)
        for names, kw in extra:
            q.add_argument(*names, **kw)
    add("provenance", cmd_provenance, "W3C PROV-JSON of a document", doc)
    add("verify", cmd_verify, "compare all files and texts with their fingerprints")
    add("guard", cmd_guard, "find private data and keys that git would publish", (("--staged",), {"action": "store_true"}))
    return p


def main(argv=None) -> int:
    a = parser().parse_args(argv)
    try:
        return a.fn(a) or 0
    except ValidationError as e:
        message = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
    except (ImportRefused, Refused, StoreError, LookupError, OSError, ValueError, yaml.YAMLError) as e:
        message = " ".join(str(e).split())
    except (psycopg.errors.RaiseException, psycopg.errors.CheckViolation, psycopg.errors.ForeignKeyViolation, psycopg.errors.InvalidTextRepresentation) as e:
        message = " ".join(e.diag.message_primary.split())
    except psycopg.errors.UndefinedTable:
        message = "The database is not prepared. Run: gtrdh db migrate"
    except psycopg.OperationalError as e:
        message = "No connection to the database. Set GTRDH_DSN. " + " ".join(str(e).split())
    print(f"gtrdh: {message}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
