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

from . import __version__, db, guard, importer, metadata, provenance
from .ingestion import ImportRefused, extract
from .store import FileStore, StoreError
from .text import script_profile


def store() -> FileStore:
    """Outside the repository by default, because the repository is public."""
    return FileStore(os.environ.get("GTRDH_STORE") or Path.home() / ".local/share/gtrdh/store")


def emit(data, as_json, lines):
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str) if as_json else "\n".join(lines))


def options(a):
    return {"encoding": a.encoding, "text_field": a.text_field, "legacy": a.legacy_acadnusx}


def problem_line(p):
    where = f" at {p['start']}" if p.get("start") is not None else ""
    return f"  [{p['severity']}] {p['code']} x{p['count']}{where}{' page ' + p['page'] if p.get('page') else ''}: {p['message']}"


def cmd_inspect(a):
    x = extract(a.file, **options(a))
    d = {"file": str(a.file), "reader": x.kind, "layers": [{"layer": l.layer, "variant": l.variant, "characters": len(l.text)} for l in x.layers],
         "scripts": dict(script_profile(x.main.text)) if x.layers else {}, "marks": dict(Counter(m.kind for m in x.main.marks)) if x.layers else {},
         "metadata_hints": x.hints, "problems": [asdict(p) for p in x.problems]}
    lines = [f"{a.file}: read as {x.kind}"] + [f"  layer {l['layer']}/{l['variant']}: {l['characters']} characters" for l in d["layers"]]
    lines += [f"  letters by script: {d['scripts']}", f"  structure: {d['marks']}", f"  metadata in the file (not accepted yet): {d['metadata_hints']}"] + [problem_line(p) for p in d["problems"]]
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
        problems = c.execute("SELECT v.version_no, p.severity, p.code, p.cases, p.message, p.start_pos, p.page FROM import_problem p JOIN document_version v ON v.run_id=p.run_id WHERE v.document_id=%s ORDER BY p.id", (a.document,)).fetchall()
    d = {"id": a.document, "title": row[0], "rights": row[1], "metadata": [dict(zip(("field", "status", "value", "certainty", "source", "from", "to"), m)) for m in meta],
         "layers": [dict(zip(("version", "representation_id", "layer", "variant", "characters", "file_sha256"), l)) for l in layers],
         "problems": [dict(zip(("version", "severity", "code", "count", "message", "start", "page"), p)) for p in problems]}
    recorded = {m["field"] for m in d["metadata"]}
    d["fields_not_looked_at"] = [f for f in metadata.FIELDS if f not in recorded]
    lines = [f"Document {a.document}: {row[0]}", "Rights: " + ", ".join(f"{k}={v}" for k, v in row[1].items() if v not in (None, False, 0)), "Metadata:"]
    for m in d["metadata"]:
        span = f" [{m['from']} to {m['to']}]" if m["from"] is not None or m["to"] is not None else ""
        lines.append(f"  {m['field']}: {m['value'] if m['value'] is not None else '-'}{span} ({m['status']}, {m['certainty']}; source: {m['source'] or '-'})")
    lines += ["  not looked at: " + ", ".join(d["fields_not_looked_at"]), "Layers:"] + [f"  version {l['version']}: {l['layer']}/{l['variant']}, {l['characters']} characters, id {l['representation_id']}" for l in d["layers"]]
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
    by = (("--by",), {"required": True, "help": "who does this"})
    reading = [(("--encoding",), {"help": "for text files that are not UTF-8"}), (("--text-field",), {"help": "column or key that holds the text"}),
               (("--legacy-acadnusx",), {"action": "store_true", "help": "you confirm that this text file is Georgian in the AcadNusx encoding"})]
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
    q.add_argument("--by", required=True)
    q.set_defaults(fn=cmd_metadata)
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
    except (ImportRefused, StoreError, LookupError, OSError, ValueError, yaml.YAMLError) as e:
        message = " ".join(str(e).split())
    except psycopg.errors.UndefinedTable:
        message = "The database is not prepared. Run: gtrdh db migrate"
    except psycopg.OperationalError as e:
        message = "No connection to the database. Set GTRDH_DSN. " + " ".join(str(e).split())
    print(f"gtrdh: {message}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
