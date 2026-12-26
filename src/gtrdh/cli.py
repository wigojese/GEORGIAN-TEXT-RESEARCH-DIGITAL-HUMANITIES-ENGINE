"""Command line. Exit codes: 0 done, 1 a check found something, 2 refused or wrong use."""
import argparse
import json
import os
import secrets
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import psycopg
import yaml
from pydantic import TypeAdapter, ValidationError

from . import __version__, claims, db, deletion, drawing, guard, importer, metadata, preprocess, provenance, readings, study
from .characters import cast
from .ingestion import ImportRefused, extract
from .narrative import units
from .preprocessing import evaluate, profiles, tokenize
from .runs import Refused
from .store import FileStore, StoreError
from .editing import apparatus, export, witnesses
from .reporting import build, write
from .stories import build as story
from .visual import compose, publish, saved, spec
from .themes import links, lists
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


def cmd_units(a):
    with db.connect() as c:
        if a.action == "template":
            print(units.template(c, a.document, a.scheme), end="")
        elif a.action == "add":
            n = units.add(c, a.document, units.read(a.file), by=a.by)
            emit({"set": n}, a.json, [f"Set {n} is stored. Nothing was overwritten. See: gtrdh units show {n}"])
        elif a.action == "list":
            r = units.sets(c, a.document)
            emit(r, a.json, [f"{x['set']}\t{x['scheme']}\t{x['marks']} marks\t{x['by']}" for x in r] or ["No marks by people yet"])
        elif a.action == "show":
            r = units.show(c, a.set)
            emit(r, a.json, [f"Set {r['set']}, document {r['document']}, {r['scheme']}, by {r['by']}. Guideline: {r['guideline']}"] + [f"  {m['start']}-{m['end']}\t{m['kind']}\t{m['title'] or ''}\t{m['begins']}\t{'; '.join(f'{k}: {v}' for k, v in m['value'].items() if k != 'title')}" for m in r["marks"]])
        else:
            r = units.compare(c, a.set, a.other, tolerance=a.within)
            emit(r, a.json, [f"{k}: {cell(v)}" for k, v in r.items()] + (["Note: both sets are by the same person: this is not agreement between readers"] if r["same_person"] else []))


def relation_line(r):
    line = f"{r['id']}\t{r['from']} > {r['to']}\t{r['type']}{' (' + r['detail'] + ')' if r['detail'] else ''}\t{r['certainty']}, {r['status']}{', proposed by a model' if r['origin'].startswith('E') else ''}{', ' + r['during'] if r['during'] else ''}"
    return "\n".join([line, *(f"    {p['place'][0]}: {' '.join((p['quote'] or '(not shown)').split())}" for p in r["passages"])])


def cmd_cast(a):
    with db.connect() as c:
        if a.action == "template":
            print(cast.template(c, a.document, a.run), end="")
        elif a.action == "add":
            r = cast.add(c, a.document, units.read(a.file), by=a.by)
            emit(r, a.json, [f"Register {r['run_id']} is stored. New relations: {r['new_relations']}"] + [f"  {k}: {n}" for k, n in sorted(r["mentions"].items(), key=lambda x: -x[1])] + [f"  {k}: {n}, open: may mean several persons" for k, n in r["open_mentions"].items()]
                 + ([f"Never found: {', '.join(r['never_found'])}. Check the forms"] if r["never_found"] else []))
        elif a.action == "relations":
            r = cast.relations(c, a.document)
            emit(r, a.json, [relation_line(x) for x in r] or ["No relations yet"])
        else:
            cast.review(c, a.relation, a.decision, by=a.by, note=a.note)
            print(f"Relation {a.relation}: {a.decision}")


def cmd_claim(a):
    with db.connect() as c:
        if a.action == "add":
            n = claims.add(c, claims.read(a.file), by=a.by, bib=a.bib)
            emit({"claim": n}, a.json, [f"Claim {n} is stored as proposed. A person confirms it: gtrdh claim review {n} confirmed"])
        elif a.action == "list":
            r = claims.listing(c, a.document)
            emit(r, a.json, [f"{x['id']}\t{x['status']}\t{x['origin']}\t{x['evidence']} grounds\t{x['statement']}" for x in r] or ["No claims yet"])
        elif a.action == "show":
            r = claims.show(c, a.claim)
            emit(r, a.json, [f"{k}: {v}" for k, v in r.items() if k not in ("evidence", "reviews") and v not in (None, False)] + ["evidence:"] + [f"  {e.pop('stance')}: {', '.join(f'{k} {v}' for k, v in e.items() if v is not None and k != 'kind')}" for e in r["evidence"]]
                 + ["reviews:"] + ([f"  {x['decision']} by {x['by']}, {x['at']:%Y-%m-%d}: {x['note'] or ''}" for x in r["reviews"]] or ["  none"]))
        else:
            claims.review(c, a.claim, a.decision, by=a.by, note=a.note)
            print(f"Claim {a.claim}: {a.decision}")


def cmd_reading(a):
    with db.connect() as c:
        if a.action == "queue":
            sys.stdout.write(readings.queue(c, a.document, checked=a.checked, each_place=a.each_place))
        else:
            r = readings.apply(c, a.document, a.file, by=a.by)
            emit(r, a.json, [f"Changed {r['words_changed']}, confirmed {r['words_confirmed']}, unchecked {r['words_unchecked']} words. The draft is kept; new set {r['annotation_set_id']}"])


def cmd_theme(a):
    if a.action == "template":
        sys.stdout.write(lists.TEMPLATE)
        return
    with db.connect() as c:
        if a.action == "add":
            n = lists.add(c, units.read(a.file), by=a.by)
            emit({"list": n}, a.json, [f"List {n} is stored. Use it: gtrdh analyse themes --documents ID --set list={n}"])
        else:
            r = lists.listing(c)
            emit(r, a.json, [f"{x['list']}\t{x['name']}\t{x['entries']} entries\t{x['by']}" for x in r] or ["No lists yet"])


def link_line(x):
    one = lambda s: s["quote"] if s["quote"] is not None else "(not shown)"
    return "\n".join([f"{x['id']}\t{x['class']}\t{x['status']}\t{x['direction']}\tby {x['by']}{', proposed by a model' if x['origin'].startswith('E') else ''}{': ' + x['note'] if x['note'] else ''}", *(f"    {s['document']}:{s['place'][0]} {s['title']}: {' '.join(one(s).split())}" for s in (x["a"], x["b"]))])


def cmd_link(a):
    with db.connect() as c:
        if a.action == "show":
            r = links.passages(c, a.run, document=a.document, limit=a.limit)
            emit(r, a.json, [f"#{x['row']}\t{x['class']}\t{x['shared_words']} words, score {x['score']:.0f}, in {x['texts_with_it']} texts{', same author' if x['same_author'] else ''}\n    {x['document']}:{x['start']} {x['title']}: {x['quote'] or '(not shown)'}\n    {x['other_document']}:{x['other_start']} {x['other_title']}: {x['other_quote'] or '(not shown)'}" for x in r])
        elif a.action == "keep":
            for row in a.rows:
                print(f"Passage {row} is link {links.keep(c, a.run, row, by=a.by)}, proposed")
        elif a.action == "add":
            n = links.add(c, units.read(a.file), by=a.by)
            emit({"link": n}, a.json, [f"Link {n} is stored as proposed"])
        elif a.action == "list":
            r = links.listing(c, a.document)
            emit(r, a.json, [link_line(x) for x in r] or ["No links yet"])
        else:
            links.review(c, a.link, a.decision, by=a.by, kind=a.kind, direction=a.direction, note=a.note)
            print(f"Link {a.link}: {a.decision}")


def cmd_witness(a):
    if a.action == "template":
        sys.stdout.write(witnesses.TEMPLATE)
        return
    with db.connect() as c:
        if a.action == "add":
            n = witnesses.add(c, units.read(a.file), by=a.by)
            emit({"register": n}, a.json, [f"Register {n} is stored. Compare: gtrdh analyse collation --documents ID ID"])
        else:
            r = witnesses.listing(c)
            emit(r, a.json, [l for w in r for l in (f"{w['title']}", *(f"  {x['siglum']}\tdocument {x['document']}\t{x['kind']}\t{x['title']}{', from ' + x['based_on'] if x['based_on'] else ''}" for x in w["witnesses"]))] or ["No work has two witnesses yet"])


def cmd_variant(a):
    with db.connect() as c:
        if a.action == "show":
            r = apparatus.show(c, a.run, kinds=a.kind, limit=a.limit)
            lines = [f"{r['total']} places. Witnesses: " + ", ".join(f"{w['siglum']} = document {w['document']}" for w in r["witnesses"])]
            for e in r["entries"]:
                lines.append(f"{e['entry']}\t{e['before'] or ''} [ ] {e['after'] or ''}" + (f"\tmoved, see {e['moved_to']}" if e["moved_to"] else ""))
                lines += [f"    {' '.join(x['witnesses'])}: {x['text'] or '-'}\t{x['class']}" for x in e["readings"]] + [f"    judged by {j['by']}: '{j['reading']}' {j['direction']}. {j['reason']}" for j in e["judgements"]]
            emit(r, a.json, lines)
        else:
            n = apparatus.judge(c, a.run, a.entry, a.witness, a.judgement, by=a.by, reason=a.reason, against=a.against, cause=a.cause, kinship=a.kinship)
            print(f"Judgement {n} is stored under the name {a.by}")


def cmd_tei(a):
    with db.connect() as c:
        if (a.document is None) == (a.run is None):
            raise ImportRefused("Name a document, or a comparison with --run")
        data = export.comparison(c, a.run, lead=a.lead) if a.run else export.document(c, a.document, layer=a.layer, variant=a.variant, characters=a.characters)
    with open(a.out, "xb") as f:
        f.write(data)
    print(f"Wrote {a.out}")


def cmd_draw(a):
    with db.connect() as c:
        drawing.write(c, a.run, a.out, a.picture)
    print(f"Wrote {a.out}")


def cmd_report(a):
    if a.action == "template":
        sys.stdout.write(build.TEMPLATE)
        return
    with db.connect() as c:
        r = build.build(c, build.read(a.file), private=a.private)
    made = write.write(r, a.out)
    print("\n".join([f"Wrote {p}" for p in made] + ([f"This is a draft. Missing: {'; '.join(r.missing)}"] if r.draft else [])))


def cmd_story(a):
    if a.action == "template":
        sys.stdout.write(story.TEMPLATES[a.kind])
        return
    with db.connect() as c:
        page = story.write(c, story.read(a.file), private=a.private)
    with open(a.out, "x", encoding="utf-8") as f:
        f.write(page)
    print(f"Wrote {a.out}. It opens in any browser and loads nothing from outside")


def cmd_visual(a):
    with db.connect() as c:
        if a.action == "list":
            x = saved.listing(c)
            for v in x["views"]:
                print(f"view {v['id']}: {v['title']}, {v['form']}, runs {', '.join(map(str, v['runs']))}")
            for s in x["stories"]:
                print(f"story {s['id']}: {s['title']}, {s['sections']} sections")
            for p in compose.listing(c):
                print(f"proposal {p['id']}: {p['title']}, by {p['maker']}, {p['sections']} sections, stories {', '.join(map(str, p['stories'])) or 'none'}")
        elif a.action == "brief":
            text = compose.brief(c, a.run)[0]
            with open(a.out, "x", encoding="utf-8") as f:
                f.write(text)
            print(f"Wrote {a.out}. It holds numbers, names and titles, and no passages")
        elif a.action in ("draft", "propose"):
            p, maker = (compose.draft(c, a.run)[0], f"gtrdh {__version__}") if a.action == "draft" else (compose.read(a.file.read_text(encoding="utf-8")), a.maker)
            n = compose.save(c, p, a.run, maker=maker, by=a.by)
            faults = compose.review(c, p, *compose.facts(c, a.run))
            print(f"Proposal {n}. It is not a story until a person decides about every section: open #/stories/proposal/{n} in gtrdh app")
            for where, list_ in [("beginning", faults["general"])] + [(f"section {i + 1}", x) for i, x in enumerate(faults["sections"])]:
                for x in list_:
                    print(f"  {where}: {x}")
        elif a.action == "save":
            data = yaml.safe_load(a.file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "sections" in data:
                print(f"Story {saved.save_story(c, spec.Story.model_validate(data), by=a.by, replaces=a.replaces)}")
            else:
                print(f"View {saved.save_view(c, spec.read(a.file, spec.View), by=a.by, replaces=a.replaces)}")
        else:
            if bool(a.story) == bool(a.view):
                raise Refused("Name one story or one or more views: --story N, or --view N --view M")
            made = publish.write(c, a.out, story=saved.story(c, a.story)["story"] if a.story else None, views=[saved.view(c, n)["view"] for n in a.view or []], private=a.private)
            print(f"Wrote {len(made)} files to {a.out}. The page needs a server, for example: python3 -m http.server -d {a.out}")


def cmd_delete(a):
    with db.connect() as c:
        p = deletion.plan(c, a.document)
        print(f"№{p['document']} {p['title']}: {p['words']} words, {p['files']} file(s), {len(p['runs'])} analyses, claims {p['claims'] or 'none'}, links {p['links'] or 'none'}, relations {len(p['relations'])}, saved views {p['views'] or 'none'}, stories {p['stories'] or 'none'}, corpora {', '.join(p['corpora']) or 'none'}")
        if p["shared_files"]:
            print("The source file stays in the store, words included, because other texts were taken from it. To remove it, delete those texts too")
        if not a.yes:
            print("Nothing was deleted. An analysis goes whole, also where it read other texts, because it may quote this one.\nTo delete for good: the same command with --reason TEXT --yes. Make a backup first if you are not sure")
            return
        r = deletion.delete(c, store(), a.document, by=a.by, reason=a.reason)
    print(f"Deleted. Record: run {r['run']}. Backups and exported files are not reached")


def cmd_app(a):
    if a.max_upload < 1:
        raise Refused("The size limit is at least 1 MB")
    from .app import server                           # the web libraries are needed only here
    with db.connect() as c:
        c.execute("SELECT 1 FROM document LIMIT 1")
    server.serve(dsn=os.environ.get("GTRDH_DSN"), store=store(), by=a.by, port=a.port, own_copies=a.own_copies, max_upload=a.max_upload * 1_000_000, token=secrets.token_urlsafe(24))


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
               (("--section",), {"help": "one work of a Markdown collection (its heading, or its number as #3), or one witness of a TEI apparatus (its sign)"})]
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
    note, decision = (("--note",), {}), (("decision",), {"choices": ["confirmed", "rejected", "revised"]})

    def group(name, fn, help, actions):
        g = s.add_parser(name, help=help).add_subparsers(dest="action", required=True)
        for action, help_, *args in actions:
            q = g.add_parser(action, help=help_)
            q.set_defaults(fn=fn)
            for names, kw in args:
                q.add_argument(*names, **kw)
    group("units", cmd_units, "divisions and marks made by a reader", (
        ("template", "a file to fill in, with headings or proposed borders", doc, (("--scheme",), {"default": "parts", "choices": list(units.SCHEMES)})), ("add", "store a reading as a new set", doc, file, by, js), ("list", "sets of a document", doc, js),
        ("show", "marks of a set", (("set",), {"type": int}), js), ("compare", "agreement of two readings", (("set",), {"type": int}), (("other",), {"type": int}), (("--within",), {"type": int, "default": 20, "help": "words by which a border may differ"}), js)))
    group("cast", cmd_cast, "register of characters and their relations", (
        ("template", "a register to fill in, from the newest candidates", doc, (("--run",), {"type": int})), ("add", "store a register and find the mentions", doc, file, by, js), ("relations", "relations with their passages", doc, js),
        ("review", "a person decides about a relation", (("relation",), {"type": int}), decision, note, by)))
    group("theme", cmd_theme, "lists of words for themes and motifs", (("template", "an empty list to fill in"), ("add", "store a list", file, by, js), ("list", "stored lists", js)))
    group("link", cmd_link, "passages that belong together in two texts", (
        ("show", "passages of a 'reuse' run, side by side", (("run",), {"type": int}), (("--document",), {"type": int}), (("--limit",), {"type": int, "default": 30}), js), ("keep", "take passages of a run into the collection", (("run",), {"type": int}), (("rows",), {"type": int, "nargs": "+"}), by),
        ("add", "store a link that you found", file, by, js), ("list", "collected links", (("--document",), {"type": int}), js),
        ("review", "a person decides about a link", (("link",), {"type": int}), decision, (("--class",), {"dest": "kind", "choices": links.CLASSES}), (("--direction",), {"choices": links.DIRECTIONS}), note, by)))
    group("witness", cmd_witness, "texts that are witnesses of one work", (("template", "a register to fill in"), ("add", "store the register", file, by, js), ("list", "works with several witnesses", js)))
    group("variant", cmd_variant, "places where witnesses differ", (
        ("show", "readings of a 'collation' run with some context", (("run",), {"type": int}), (("--kind",), {"action": "append", "choices": ["orthographic", "abbreviation", "morphological", "lexical", "word_order", "absent_here", "present_here", "unclassified"]}), (("--limit",), {"type": int, "default": 30}), js),
        ("judge", "a person says which reading is primary", (("run",), {"type": int}), (("entry",), {"type": int}), (("witness",), {}), (("judgement",), {"choices": apparatus.DIRECTIONS}), (("--reason",), {"required": True}), (("--against",), {"help": "sign of the witness with the other reading"}),
         (("--cause",), {"help": "for example: eye-skip, gloss, modern spelling"}), (("--kinship",), {"choices": apparatus.KINSHIP}), by)))
    add("tei", cmd_tei, "write a text, or a comparison of witnesses, as TEI P5", (("document",), {"type": int, "nargs": "?"}), (("--run",), {"type": int, "help": "a 'collation' run"}), (("--lead",), {"help": "witness that gives punctuation and paragraphs"}), (("--layer",), {"default": "corrected", "choices": ["corrected", "normalized"]}), variant,
        (("--characters",), {"action": "store_true", "help": "also names of the register of characters"}), (("--out",), {"required": True, "type": Path}))
    group("claim", cmd_claim, "interpretations with evidence, limits and other explanations", (
        ("add", "store a claim", file, (("--bib",), {"type": Path, "help": "bibliography, by default the one of the project"}), by, js), ("list", "claims", (("--document",), {"type": int}), js), ("show", "a claim with its evidence", (("claim",), {"type": int}), js),
        ("review", "a person decides about a claim", (("claim",), {"type": int}), decision, note, by)))
    group("reading", cmd_reading, "check lemmas and forms by hand", (
        ("queue", "table of readings to check, frequent and doubtful first", doc, (("--each-place",), {"action": "store_true", "help": "one row for every place"}), (("--checked",), {"action": "store_true", "help": "also those already checked"})), ("apply", "store the checked table as a new set", doc, file, by, js)))
    add("delete", cmd_delete, "remove a text for good, with everything that quotes it", (("document",), {"type": int}), (("--reason",), {"default": ""}), (("--yes",), {"action": "store_true"}), by)
    add("app", cmd_app, "the research interface in the browser, for this computer only", (("--port",), {"type": int, "default": 8017}), (("--own-copies",), {"action": "store_true", "help": "you hold these copies lawfully and read them on your own computer: show texts in full. Nothing more may leave the program"}),
        (("--max-upload",), {"type": int, "default": 50, "help": "largest file in MB"}), by)
    m = s.add_parser("report", help="a report from stored runs and claims").add_subparsers(dest="action", required=True)
    m.add_parser("template", help="print an empty sheet").set_defaults(fn=cmd_report)
    q = m.add_parser("write", help="write the report; the ending of the name chooses the format: " + ", ".join(write.FORMATS))
    q.add_argument("file", type=Path)
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--private", action="store_true", help="for your own use, with numbers from texts whose rights record keeps them here")
    q.set_defaults(fn=cmd_report)
    m = s.add_parser("story", help="a visual story of one work, a page to scroll through").add_subparsers(dest="action", required=True)
    q = m.add_parser("template", help="print an empty sheet: verse for poems in shairi, prose for prose")
    q.add_argument("kind", choices=list(story.KINDS))
    q.set_defaults(fn=cmd_story)
    q = m.add_parser("write", help="write the page from stored runs")
    q.add_argument("file", type=Path)
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--private", action="store_true", help="for your own use, from a text whose rights record keeps its numbers here")
    q.set_defaults(fn=cmd_story)
    m = s.add_parser("visual", help="views of results and stories made of them").add_subparsers(dest="action", required=True)
    m.add_parser("list", help="saved views and stories").set_defaults(fn=cmd_visual)
    q = m.add_parser("save", help="check a sheet against the stored results and keep it")
    q.add_argument("file", type=Path)
    q.add_argument("--replaces", type=int, help="number of the version this one changes")
    q.add_argument(by[0][0], **by[1])
    q.set_defaults(fn=cmd_visual)
    for name, what in (("brief", "what a language model needs to propose a storyboard: numbers and rules, no passages"), ("draft", "a plain storyboard by fixed rules"), ("propose", "keep the storyboard a model wrote, for a person to review")):
        q = m.add_parser(name, help=what)
        if name == "propose":
            q.add_argument("file", type=Path)
            q.add_argument("--maker", required=True, help="which model wrote it")
        q.add_argument("--run", type=int, action="append", required=True)
        if name == "brief":
            q.add_argument("--out", required=True, type=Path)
        else:
            q.add_argument(by[0][0], **by[1])
        q.set_defaults(fn=cmd_visual)
    q = m.add_parser("export", help="write a folder that opens without the program")
    q.add_argument("--story", type=int)
    q.add_argument("--view", type=int, action="append")
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--private", action="store_true", help="for your own use: whole passages, also from texts whose rights record keeps them here")
    q.set_defaults(fn=cmd_visual)
    add("draw", cmd_draw, "picture (SVG) of a finished analysis", (("run",), {"type": int}), (("--picture",), {"help": "which one, if the run has several"}), (("--out",), {"required": True, "type": Path}))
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
