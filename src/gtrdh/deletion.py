"""Removing a text for good, with everything that quotes it: withdrawn rights, a mistake, a double.

Stored texts and results cannot be changed, and that stays the rule. This module is the one exception. It follows the
foreign keys of the database from the document outwards, so a table added later is not forgotten."""
from collections import defaultdict

from psycopg import sql

from .runs import Method, Refused, recorded

METHOD = Method("delete", "1", "Deletion of a text", "tested", "Which text was removed, by whom and why?", "number of the document", "the person has the right to decide this",
                "copies made earlier (backups, exports) are not reached", "the title and the words are not kept in the record")
# The run that found something may go while the finding of a person stays: only the reference is emptied.
LOOSE = {("text_link", "run_id"), ("claim", "run_id"), ("visualization", "replaces_id"), ("visual_story", "replaces_id")}
CONTENT = ("representation", "source_file")


def _keys(conn) -> dict[str, list[tuple[str, str]]]:
    """parent table -> [(child table, column that holds the parent's id)]"""
    out = defaultdict(list)
    for child, column, parent in conn.execute("""SELECT c.conrelid::regclass::text, a.attname, c.confrelid::regclass::text FROM pg_constraint c
            CROSS JOIN LATERAL unnest(c.conkey, c.confkey) AS k(mine, theirs) JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.mine JOIN pg_attribute b ON b.attrelid=c.confrelid AND b.attnum=k.theirs
            WHERE c.contype='f' AND b.attname='id' ORDER BY 1, 2"""):
        out[parent].append((child, column))
    return out


def _spread(conn, keys, start: dict[str, set]) -> dict[str, set]:
    """Rows that cannot exist without the given ones. Tables without an id have only references and need no further step."""
    with_id = {r[0] for r in conn.execute("SELECT table_name FROM information_schema.columns WHERE table_schema='public' AND column_name='id'")}
    found, todo = defaultdict(set), [(t, set(ids)) for t, ids in start.items() if ids]
    while todo:
        table, ids = todo.pop()
        new = ids - found[table]
        if not new:
            continue
        found[table] |= new
        for child, column in keys[table]:
            if child in with_id and (child, column) not in LOOSE:
                got = {r[0] for r in conn.execute(sql.SQL("SELECT id FROM {} WHERE {} = ANY(%s)").format(sql.Identifier(child), sql.Identifier(column)), (list(new),))}
                if got:
                    todo.append((child, got))
        if table == "evidence":                    # a claim without its evidence would be an assertion about nothing
            todo.append(("claim", {r[0] for r in conn.execute("SELECT claim_id FROM claim_evidence WHERE evidence_id = ANY(%s)", (list(new),))}))
            todo.append(("entity_relation", {r[0] for r in conn.execute("SELECT relation_id FROM relation_evidence WHERE evidence_id = ANY(%s)", (list(new),))}))
        if table == "representation":              # every analysis that read the text may quote it
            todo.append(("analysis_run", {r[0] for r in conn.execute("SELECT run_id FROM run_input WHERE representation_id = ANY(%s)", (list(new),))}))
        if table == "analysis_run":                # a picture without its numbers would show nothing
            for shown in ("visualization", "visual_story", "visual_proposal"):
                todo.append((shown, {r[0] for r in conn.execute(sql.SQL("SELECT {} FROM {} WHERE run_id = ANY(%s)").format(sql.Identifier(shown + "_id"), sql.Identifier(shown + "_run")), (list(new),))}))
    return found


def _scope(conn, document: int) -> dict[str, set]:
    row = conn.execute("SELECT d.witness_id, d.rights_id, w.expression_id, e.work_id FROM document d LEFT JOIN witness w ON w.id=d.witness_id LEFT JOIN expression e ON e.id=w.expression_id WHERE d.id=%s", (document,)).fetchone()
    if row is None:
        raise Refused(f"There is no document {document}")
    witness, rights, expression, work = row
    keys, one = _keys(conn), lambda q, *a: {r[0] for r in conn.execute(q, a)}
    # The runs that only made this text: import, division into words, spelling layers.
    made = one("""SELECT run_id FROM document_version WHERE document_id=%s AND run_id IS NOT NULL UNION SELECT r.run_id FROM representation r JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s AND r.run_id IS NOT NULL
        UNION SELECT z.run_id FROM tokenization z JOIN representation r ON r.id=z.representation_id JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s AND z.run_id IS NOT NULL""", document, document, document)
    start = {"document": {document}, "analysis_run": made}
    # The work stays if another text belongs to it, and so does the register of characters.
    if witness and not one("SELECT id FROM document WHERE witness_id=%s AND id<>%s", witness, document):
        if one("SELECT id FROM witness WHERE based_on_id=%s", witness):
            raise Refused(f"Another witness is based on document {document}. Register the witnesses again without this link first")
        start["witness"] = {witness}
        if not one("SELECT id FROM witness WHERE expression_id=%s AND id<>%s", expression, witness):
            start["expression"] = {expression}
            if not one("SELECT id FROM expression WHERE work_id=%s AND id<>%s", work, expression):
                start["work"] = {work}
    found = _spread(conn, keys, start)
    others = one("SELECT d.document_id FROM representation r JOIN document_version d ON d.id=r.document_version_id WHERE r.id = ANY(%s) AND d.document_id<>%s", list(found["representation"]), document) | (found["document"] - {document})
    if others:
        raise Refused(f"Document(s) {', '.join(map(str, sorted(others)))} would go too. Nothing was deleted")
    files = one("SELECT source_file_id FROM document_version WHERE document_id=%s", document)
    found["source_file"] = files - one("SELECT source_file_id FROM document_version WHERE document_id<>%s", document) - one("SELECT source_file_id FROM page_image WHERE NOT id = ANY(%s) AND source_file_id IS NOT NULL", list(found["page_image"]))
    if not one("SELECT id FROM document WHERE rights_id=%s AND id<>%s", rights, document) and not one("SELECT id FROM source_file WHERE rights_id=%s AND NOT id = ANY(%s)", rights, list(found["source_file"])):
        found["rights_record"] = {rights}
    for table in [t for t in found if found[t]]:    # statements and corrections name their subject without a foreign key
        found["assertion"] |= one("SELECT id FROM assertion WHERE subject_table=%s AND subject_id = ANY(%s)", table, list(found[table]))
        found["human_correction"] |= one("SELECT id FROM human_correction WHERE target_table=%s AND target_id = ANY(%s)", table, list(found[table]))
    return {t: ids for t, ids in found.items() if ids}


def plan(conn, document: int) -> dict:
    """What would go. Nothing is changed."""
    s = _scope(conn, document)
    ids = lambda t: sorted(s.get(t, ()))
    runs = conn.execute("""SELECT r.id FROM analysis_run r JOIN method m ON m.id=r.method_id WHERE r.id = ANY(%s) AND EXISTS (SELECT 1 FROM run_result x WHERE x.run_id=r.id) ORDER BY 1""", (ids("analysis_run"),)).fetchall()
    return {"document": document, "title": conn.execute("SELECT title FROM document WHERE id=%s", (document,)).fetchone()[0], "words": conn.execute("SELECT count(*) FROM token WHERE id = ANY(%s) AND kind='word'", (ids("token"),)).fetchone()[0], "runs": [r[0] for r in runs], "claims": ids("claim"), "links": ids("text_link"),
            "relations": ids("entity_relation"), "views": ids("visualization"), "stories": ids("visual_story"), "files": len(s.get("source_file", ())), "shared_files": conn.execute("SELECT count(DISTINCT source_file_id) FROM document_version WHERE document_id=%s AND NOT source_file_id = ANY(%s)", (document, ids("source_file"))).fetchone()[0],
            "corpora": [r[0] for r in conn.execute("SELECT DISTINCT c.name FROM corpus c JOIN corpus_version v ON v.corpus_id=c.id JOIN corpus_member m ON m.corpus_version_id=v.id WHERE m.representation_id = ANY(%s) ORDER BY 1", (ids("representation"),))]}


def delete(conn, store, document: int, *, by: str, reason: str) -> dict:
    """Remove the text. The record keeps the number, the person, the reason and how much went, not the title or the words."""
    if not (reason or "").strip():
        raise Refused("Say why the text goes: --reason")
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    p, scope, keys = plan(conn, document), _scope(conn, document), _keys(conn)
    files = [r[0].strip() for r in conn.execute("SELECT sha256 FROM source_file WHERE id = ANY(%s)", (list(scope.get("source_file", ())),))]
    links = [(parent, child, column) for parent, kids in keys.items() for child, column in kids if parent in scope]
    tables = sorted({*scope, *(child for _, child, _ in links)})
    note = {"document": document, "reason": reason.strip(), "words": p["words"], "runs": p["runs"], "claims": p["claims"], "links": p["links"], "views": p["views"], "stories": p["stories"], "files": len(files)}
    with recorded(conn, METHOD, "Delete a text", by=by, parameters=note) as run:
        # Only the triggers that protect content are off, only inside this transaction. The foreign keys keep watching.
        for t in tables:
            conn.execute(sql.SQL("ALTER TABLE {} DISABLE TRIGGER USER").format(sql.Identifier(t)))
        for parent, child, column in links:
            where = sql.SQL("{} = ANY(%s)").format(sql.Identifier(column)), (list(scope[parent]),)
            if (child, column) in LOOSE:
                conn.execute(sql.SQL("UPDATE {} SET {} = NULL WHERE ").format(sql.Identifier(child), sql.Identifier(column)) + where[0], where[1])
            elif child not in scope:                # tables that only tie two others together
                conn.execute(sql.SQL("DELETE FROM {} WHERE ").format(sql.Identifier(child)) + where[0], where[1])
        left = dict(scope)
        while left:                                 # children before parents
            free = [t for t in left if not any(child in left and child != t for child, column in keys[t] if (child, column) not in LOOSE)]
            if not free:
                raise Refused("The order of deletion is not clear. Nothing was deleted; please report this")
            for t in free:
                conn.execute(sql.SQL("DELETE FROM {} WHERE id = ANY(%s)").format(sql.Identifier(t)), (list(left.pop(t)),))
        for t in tables:
            conn.execute(sql.SQL("ALTER TABLE {} ENABLE TRIGGER USER").format(sql.Identifier(t)))
    for sha in files:                               # after the database: a file without a record harms nobody, a record without a file does
        path = store.path(sha)
        if path.exists():
            path.chmod(0o600)
            path.unlink()
    return {**p, "run": run.id}
