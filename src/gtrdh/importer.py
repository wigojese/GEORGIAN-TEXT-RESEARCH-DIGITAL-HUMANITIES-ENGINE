"""Import: file, rights, metadata, text layers and problems, recorded as one run.

The run is written first and separately, so a failed import stays visible. Everything else is one transaction.
"""
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from psycopg.types.json import Jsonb

from . import __version__, runs
from .ingestion import ImportRefused, extract
from .ingestion.api import DEFAULT_MAX_BYTES
from .metadata import ImportRecord, MetaField, check_fields
from .runs import agent
from .store import FileStore, StoreError

METHOD_CARD = {
    "question": "What does this file contain, exactly as it stands?",
    "variables": "characters, pages, paragraphs, lines, editorial marks",
    "assumptions": "the file is what its name and content say",
    "confounders": "font encodings, lost characters, conversion by other software",
    "limits": "no recognition of scanned pages, no judgement on the quality of the edition",
}
EXPRESSION_KINDS = {"original", "translation", "adaptation", "paraphrase", "compilation", "redaction"}
TEI_STRUCTURE = {"division", "paragraph", "stanza", "verse_line", "heading", "speech", "speaker", "item", "stage", "utterance", "page", "column", "line_break", "milestone"}


class ImportFailed(ImportRefused):
    def __init__(self, message, run_id):
        super().__init__(message)
        self.run_id = run_id


@dataclass
class Imported:
    document_id: int
    version_id: int
    version_no: int
    run_id: int
    sha256: str
    main_representation_id: int | None
    problems: int


def _one(conn, sql, *args):
    return conn.execute(sql, args).fetchone()[0]


def environment() -> dict:
    return runs.environment(("lxml", "pypdfium2", "psycopg"))


def _start_run(conn, who, path, sha, options) -> int:
    conn.execute("INSERT INTO method (code, version, name, maturity, card) VALUES ('ingest', %s, 'File import', 'tested', %s) ON CONFLICT DO NOTHING", (__version__, Jsonb(METHOD_CARD)))
    run = _one(conn, "INSERT INTO analysis_run (method_id, question, parameters, environment, started_by) SELECT id, %s, %s, %s, %s FROM method WHERE code='ingest' AND version=%s RETURNING id",
               f"Import of {path.name}", Jsonb({"file_name": path.name, "sha256": sha, **options}), Jsonb(environment()), agent(conn, who), __version__)
    conn.commit()
    return run


def import_file(conn, store: FileStore, path, record: ImportRecord | None, *, by: str, document_id: int | None = None, change_note: str | None = None,
                retrieved_from: str | None = None, encoding=None, text_field=None, legacy=False, section=None, max_bytes=DEFAULT_MAX_BYTES) -> Imported:
    """Import a file as a new document, or as the next version of `document_id` (then the rights of that document apply)."""
    path = Path(path)
    if (record is None) == (document_id is None):
        raise ImportRefused("Give either a record for a new document or the number of an existing document")
    if not by.strip():
        raise ImportRefused("Say who imports the file")
    if document_id is None:
        may_store = record.rights.may_store
    else:
        row = conn.execute("SELECT r.may_store FROM document d JOIN rights_record r ON r.id=d.rights_id WHERE d.id=%s", (document_id,)).fetchone()
        if row is None:
            raise ImportRefused(f"There is no document {document_id}")
        may_store = row[0]
    if not may_store:
        raise ImportRefused("The rights record does not allow storing this text (may_store is false). Check the terms first")
    if path.stat().st_size > max_bytes:
        raise ImportRefused(f"The file is larger than the limit of {max_bytes} bytes")
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if section is not None:                            # a number and a name may mean the same part
        section = extract(path, encoding=encoding, section=section, max_bytes=max_bytes).parameters["section_place"], section
    seen = conn.execute("SELECT v.document_id FROM document_version v JOIN source_file f ON f.id=v.source_file_id WHERE f.sha256=%s AND v.section_start IS NOT DISTINCT FROM %s ORDER BY 1 LIMIT 1", (sha, section and section[0][0])).fetchone()
    if seen:
        raise ImportRefused(f"This file was already imported as document {seen[0]}")
    options = {k: v for k, v in {"encoding": encoding, "text_field": text_field, "legacy": legacy, "section": section and section[1]}.items() if v}
    run = _start_run(conn, by, path, sha, options)
    try:
        x = extract(path, encoding=encoding, text_field=text_field, legacy=legacy, section=section and section[1], max_bytes=max_bytes)
        stored = store.put(data)
        if stored.sha256 != sha:
            raise ImportRefused("The file changed while it was being imported")
        result = _write(conn, stored, path, record, x, run, by, document_id, change_note, retrieved_from)
        conn.commit()
        return result
    except Exception as e:
        conn.rollback()
        conn.execute("UPDATE analysis_run SET status='failed', error=%s, finished_at=clock_timestamp() WHERE id=%s", (f"{type(e).__name__}: {e}", run))
        conn.commit()
        if isinstance(e, ImportRefused):
            raise ImportFailed(str(e), run) from e
        raise


def _new_document(conn, record: ImportRecord, who: int) -> int:
    r = record.rights
    rights = _one(conn, "INSERT INTO rights_record (licence, rights_holder, basis, checked_on, may_store, may_show_full, snippet_chars, may_export_text, may_export_derived, may_send_external, may_train, commercial_use, notes)"
                  " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id", r.licence, r.rights_holder, r.basis, r.checked_on, r.may_store, r.may_show_full, r.snippet_chars,
                  r.may_export_text, r.may_export_derived, r.may_send_external, r.may_train, r.commercial_use, r.notes)
    m = record.metadata
    title = m["title"].value.strip()
    kind = m["original_or_translation"].value if "original_or_translation" in m else None
    mark = m["shelfmark"].value if "shelfmark" in m else None
    work = _one(conn, "INSERT INTO work (title) VALUES (%s) RETURNING id", title)
    expression = _one(conn, "INSERT INTO expression (work_id, kind) VALUES (%s,%s) RETURNING id", work, kind if kind in EXPRESSION_KINDS else "unknown")
    witness = _one(conn, "INSERT INTO witness (expression_id, kind, shelfmark) VALUES (%s,'unknown',%s) RETURNING id", expression, str(mark) if mark else None)
    doc = _one(conn, "INSERT INTO document (witness_id, title, rights_id) VALUES (%s,%s,%s) RETURNING id", witness, title, rights)
    _statements(conn, doc, m, who)
    return doc


def _statements(conn, doc, metadata: dict[str, MetaField], who: int):
    check_fields(metadata)
    batch = _one(conn, "SELECT nextval('assertion_batch')")
    for name, f in metadata.items():
        previous = conn.execute("SELECT max(id) FROM document_metadata WHERE subject_id=%s AND property=%s", (doc, name)).fetchone()[0]
        for s in f.statements or [f]:
            conn.execute("INSERT INTO assertion (subject_table, subject_id, property, value, stated_text, date_from, date_to, certainty, source_note, origin, recorded_by, supersedes_id, batch_id)"
                         " VALUES ('document',%s,%s,%s,%s,%s,%s,%s,%s,'F_human_annotation',%s,%s,%s)",
                         (doc, name, Jsonb({"status": f.status, "value": s.value}), s.value if isinstance(s.value, str) else None, s.date_from, s.date_to, f.certainty, s.source, who, previous, batch))


def set_metadata(conn, document_id: int, metadata: dict[str, MetaField], *, by: str):
    """Record new statements. Earlier ones stay and are marked as replaced by the newer batch."""
    if conn.execute("SELECT 1 FROM document WHERE id=%s", (document_id,)).fetchone() is None:
        raise ImportRefused(f"There is no document {document_id}")
    _statements(conn, document_id, metadata, agent(conn, by))
    conn.commit()


def _write(conn, stored, path, record, x, run, by, document_id, change_note, retrieved_from) -> Imported:
    who = agent(conn, by)
    if document_id is None:
        doc, no = _new_document(conn, record, who), 1
    else:
        doc = _one(conn, "SELECT id FROM document WHERE id=%s FOR UPDATE", document_id)
        no = _one(conn, "SELECT max(version_no)+1 FROM document_version WHERE document_id=%s", doc)
    rights = _one(conn, "SELECT rights_id FROM document WHERE id=%s", doc)
    mtime = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    known = conn.execute("SELECT id FROM source_file WHERE sha256=%s", (stored.sha256,)).fetchone()      # another part of the same file
    file_id = known[0] if known else _one(conn, "INSERT INTO source_file (sha256, bytes, media_type, storage_path, original_name, retrieved_from, retrieved_at, rights_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                   stored.sha256, stored.bytes, x.media_type, stored.relative_path, path.name, retrieved_from, mtime if retrieved_from else None, rights)
    ver = _one(conn, "INSERT INTO document_version (document_id, version_no, source_file_id, change_note, run_id, section, section_start) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
               doc, no, file_id, change_note, run, x.parameters.get("section"), x.parameters.get("section_place", [None])[0])
    ids, main = {}, None
    for l in x.layers:
        rid = _one(conn, "INSERT INTO representation (document_version_id, layer, variant, body, body_sha256, derived_from_id, run_id) VALUES (%s,%s,%s,%s,'',%s,%s) RETURNING id",
                   ver, l.layer, l.variant, l.text, ids.get(l.derived_from), run)
        ids[l.variant] = rid
        if l is x.main:
            main = rid
        with conn.cursor() as c:                       # COPY, because the database checks positions once per statement
            if l.alignment:
                with c.copy("COPY representation_alignment (representation_id, ord, start_pos, end_pos, parent_start, parent_end, rule) FROM STDIN") as copy:
                    for i, a in enumerate(l.alignment, 1):
                        copy.write_row((rid, i, a.start, a.end, a.parent_start, a.parent_end, a.rule))
            groups: dict[str, list] = {}
            for m in l.marks:
                scheme = "gtrdh-structure" if x.kind != "tei" or m.kind in TEI_STRUCTURE else "tei-editorial"
                groups.setdefault(scheme, []).append(m)
            for scheme, marks in groups.items():
                sid = _one(conn, "INSERT INTO segment_set (representation_id, scheme, scheme_version, origin, run_id, is_draft) VALUES (%s,%s,'1','A_source',%s,false) RETURNING id", rid, scheme, run)
                count: dict[str, int] = {}
                rows = []
                for m in sorted(marks, key=lambda m: (m.start, -m.end)):
                    count[m.kind] = count.get(m.kind, 0) + 1
                    rows.append((sid, rid, m.kind, count[m.kind], m.label, Jsonb(m.value) if m.value else None, m.start, m.end))
                with c.copy("COPY segment (segment_set_id, representation_id, kind, ord, label, value, start_pos, end_pos) FROM STDIN") as copy:
                    for r in rows:
                        copy.write_row(r)
    if x.kind == "image":
        conn.execute("INSERT INTO page_image (witness_id, source_file_id) SELECT witness_id, %s FROM document WHERE id=%s", (file_id, doc))
    for p in x.problems:
        conn.execute("INSERT INTO import_problem (run_id, representation_id, code, severity, message, start_pos, end_pos, page, cases) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                     (run, main, p.code, p.severity, p.message, p.start, p.end, p.page, p.count))
    conn.execute("UPDATE analysis_run SET status='succeeded', finished_at=clock_timestamp(), parameters = parameters || %s WHERE id=%s",
                 (Jsonb({**x.parameters, "reader": x.kind, "hints_in_file": x.hints}), run))
    return Imported(doc, ver, no, run, stored.sha256, main, len(x.problems))


def verify(conn, store: FileStore) -> list[str]:
    """Compare every stored file and every text layer with its fingerprint."""
    out = []
    known = {r[0].strip() for r in conn.execute("SELECT sha256 FROM source_file")}
    for sha in sorted(known):
        try:
            store.read(sha)
        except StoreError as e:
            out.append(str(e))
    with conn.cursor(name="bodies") as c:
        for rid, body, sha in c.execute("SELECT id, body, body_sha256 FROM representation"):
            if hashlib.sha256(body.encode("utf-8")).hexdigest() != sha:
                out.append(f"Text layer {rid} does not match its fingerprint")
    return out
