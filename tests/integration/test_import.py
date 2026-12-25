import json

import psycopg
import pytest

from gtrdh import db, provenance
from gtrdh.importer import ImportFailed, import_file, set_metadata, verify
from gtrdh.ingestion import ImportRefused
from gtrdh.metadata import ImportRecord, MetaField

pytestmark = pytest.mark.db
TEXT = "პირველი აბზაცი.\n\nმეორე აბზაცი."


@pytest.fixture
def rec(record):
    return ImportRecord.model_validate(record)


@pytest.fixture
def txt(tmp_path):
    def make(s=TEXT, name="a.txt"):
        p = tmp_path / name
        p.write_text(s, encoding="utf-8")
        return p
    return make


def one(conn, q, *a):
    return conn.execute(q, a).fetchone()


def test_migrations_run_once(conn):
    assert db.migrate(conn) == [] and one(conn, "SELECT count(*) FROM schema_migration")[0] == len(db.migration_files())


def test_original_text_and_file_come_back_unchanged(conn, store, txt, rec):
    p = txt()
    r = import_file(conn, store, p, rec, by="Tester")
    assert one(conn, "SELECT body FROM representation WHERE id=%s", r.main_representation_id)[0] == TEXT
    assert store.read(r.sha256) == p.read_bytes()
    segs = conn.execute("SELECT kind, substr(r.body, s.start_pos+1, s.end_pos-s.start_pos) FROM segment s JOIN representation r ON r.id=s.representation_id WHERE r.id=%s AND kind='paragraph' ORDER BY ord", (r.main_representation_id,)).fetchall()
    assert [s[1] for s in segs] == ["პირველი აბზაცი.", "მეორე აბზაცი."]


def test_storage_must_be_allowed(conn, store, txt, record):
    record["rights"]["may_store"] = False
    with pytest.raises(ImportRefused, match="may_store"):
        import_file(conn, store, txt("უფლება"), ImportRecord.model_validate(record), by="T")
    assert store.all() == set()


def test_same_file_is_not_imported_twice(conn, store, txt, rec):
    p = txt("ორჯერ")
    a = import_file(conn, store, p, rec, by="T")
    with pytest.raises(ImportRefused, match=f"document {a.document_id}"):
        import_file(conn, store, p, rec, by="T")


def test_works_of_one_file_become_separate_documents(conn, store, txt, rec):
    p = txt("ყდა\n\n# პირველი\n\nერთი.\n\n# მეორე\n\nორი.\n", "c.md")
    a = import_file(conn, store, p, rec, by="T", section="პირველი")
    b = import_file(conn, store, p, rec, by="T", section="მეორე")
    assert a.document_id != b.document_id and a.sha256 == b.sha256
    assert one(conn, "SELECT count(*) FROM source_file WHERE sha256=%s", a.sha256)[0] == 1
    assert conn.execute("SELECT section FROM document_version WHERE document_id = ANY(%s) ORDER BY id", ([a.document_id, b.document_id],)).fetchall() == [("პირველი",), ("მეორე",)]
    assert store.read(b.sha256) == p.read_bytes()
    with pytest.raises(ImportRefused, match=f"document {b.document_id}"):
        import_file(conn, store, p, rec, by="T", section="#2")


def test_a_long_collection_is_stored_in_reasonable_time(conn, store, txt, rec):
    import time
    p = txt("".join(f"\\- აბზაცი {i} " + "სიტყვა და სხვა სიტყვა " * 12 + "\n\n" for i in range(3000)), "long.md")
    t = time.time()
    r = import_file(conn, store, p, rec, by="T")
    assert time.time() - t < 15                    # row by row it took minutes: every row made the database read the whole text again
    assert one(conn, "SELECT count(*) FROM segment WHERE representation_id=%s AND kind='paragraph'", r.main_representation_id)[0] == 3000


def test_a_correction_is_a_new_version(conn, store, txt, rec):
    a = import_file(conn, store, txt("ვერსია ერთი"), rec, by="T")
    b = import_file(conn, store, txt("ვერსია ორი", "b.txt"), None, by="T", document_id=a.document_id, change_note="typing error")
    assert (a.document_id, b.version_no) == (b.document_id, 2)
    assert one(conn, "SELECT body FROM representation WHERE id=%s", a.main_representation_id)[0] == "ვერსია ერთი"


def test_a_failed_import_leaves_a_record_and_no_text(conn, store, tmp_path, rec):
    p = tmp_path / "bad.json"
    p.write_text("{broken")
    before = one(conn, "SELECT count(*) FROM document")[0]
    with pytest.raises(ImportFailed) as e:
        import_file(conn, store, p, rec, by="T")
    run = one(conn, "SELECT status, error FROM analysis_run WHERE id=%s", e.value.run_id)
    assert run[0] == "failed" and "JSON" in run[1]
    assert one(conn, "SELECT count(*) FROM document")[0] == before and store.all() == set()


def test_legacy_word_file_keeps_both_layers_aligned(conn, store, make_docx, rec):
    body = "<w:p><w:r><w:rPr><w:rFonts w:ascii='AcadNusx' w:hAnsi='AcadNusx'/></w:rPr><w:t>leqsi</w:t></w:r><w:r><w:t> x</w:t></w:r></w:p>"
    r = import_file(conn, store, make_docx(body), rec, by="T")
    rows = conn.execute("SELECT variant, body FROM representation WHERE document_version_id=%s ORDER BY id", (r.version_id,)).fetchall()
    assert rows == [("as_encoded", "leqsi x"), ("default", "ლექსი x")]
    assert one(conn, "SELECT count(*) FROM representation_alignment WHERE representation_id=%s", r.main_representation_id)[0] == 2


def test_tei_layers_and_editorial_marks(conn, store, tmp_path, rec):
    p = tmp_path / "t.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><ab>ქ<ex>რისტ</ex>ე<gap reason="lost"/></ab></body></text></TEI>', encoding="utf-8")
    r = import_file(conn, store, p, rec, by="T")
    assert conn.execute("SELECT layer::text, body FROM representation WHERE document_version_id=%s ORDER BY id", (r.version_id,)).fetchall() == [("diplomatic", "ქე"), ("corrected", "ქრისტე")]
    assert one(conn, "SELECT s.value->>'reason' FROM segment s WHERE kind='gap' AND representation_id=%s", r.main_representation_id)[0] == "lost"


def test_image_is_stored_without_text(conn, store, tmp_path, rec):
    p = tmp_path / "f1.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"1" * 30)
    r = import_file(conn, store, p, rec, by="T")
    assert r.main_representation_id is None and one(conn, "SELECT count(*) FROM page_image pi JOIN source_file f ON f.id=pi.source_file_id WHERE f.sha256=%s", r.sha256)[0] == 1


def test_metadata_keeps_unknown_disputed_and_history(conn, store, txt, record):
    record["metadata"] |= {"genre": {"status": "unknown"}, "author": {"status": "disputed", "statements": [{"value": "ა", "source": "s1"}, {"value": "ბ", "source": "s2"}]}}
    r = import_file(conn, store, txt("მეტა"), ImportRecord.model_validate(record), by="T")
    def current(p):
        return conn.execute("SELECT value->>'status', value->>'value', certainty, source_note FROM document_metadata WHERE subject_id=%s AND property=%s ORDER BY id", (r.document_id, p)).fetchall()
    assert current("genre") == [("unknown", None, "unknown", None)]
    assert current("author") == [("disputed", "ა", "disputed", "s1"), ("disputed", "ბ", "disputed", "s2")]
    assert current("editor") == []
    set_metadata(conn, r.document_id, {"author": MetaField(status="known", value="ა", source="s3")}, by="U")
    assert current("author") == [("known", "ა", "certain", "s3")]
    assert one(conn, "SELECT count(*) FROM assertion WHERE subject_table='document' AND subject_id=%s AND property='author'", r.document_id)[0] == 3


def test_a_statement_cannot_be_edited(conn, store, txt, rec):
    r = import_file(conn, store, txt("უცვლელი"), rec, by="T")
    with pytest.raises(psycopg.errors.RaiseException, match="never changed"):
        conn.execute("UPDATE assertion SET certainty='unknown' WHERE subject_id=%s", (r.document_id,))


def test_problems_and_run_are_recorded(conn, store, txt, rec):
    r = import_file(conn, store, txt("დაზიან\ufffdბული"), rec, by="Tester")
    assert one(conn, "SELECT code, start_pos FROM import_problem WHERE run_id=%s", r.run_id) == ("replacement-character", 6)
    status, env, params, who = one(conn, "SELECT r.status, r.environment, r.parameters, a.preferred_name FROM analysis_run r JOIN agent a ON a.id=r.started_by WHERE r.id=%s", r.run_id)
    assert status == "succeeded" and env["gtrdh"] and params["encoding"] == "utf-8" and who == "Tester"


def test_provenance_connects_file_run_text_and_people(conn, store, txt, rec):
    r = import_file(conn, store, txt("წარმომავლობა"), rec, by="Tester")
    p = provenance.export(conn, r.document_id)
    json.dumps(p)
    rep, run = f"gtrdh:representation/{r.main_representation_id}", f"gtrdh:run/{r.run_id}"
    assert any(g["prov:entity"] == rep and g["prov:activity"] == run for g in p["wasGeneratedBy"].values())
    assert any(u["prov:entity"] == f"gtrdh:file/{r.sha256}" for u in p["used"].values())
    assert "Tester" in {a.get("prov:label") for a in p["agent"].values()}


def test_verify_finds_damage(conn, store, txt, rec):
    r = import_file(conn, store, txt("შემოწმება"), rec, by="T")
    def mine():
        return [e for e in verify(conn, store) if r.sha256 in e]
    assert mine() == []
    f = store.path(r.sha256)
    f.chmod(0o644)
    f.write_bytes(b"x")
    assert len(mine()) == 1 and "changed" in mine()[0]


@pytest.mark.parametrize("sql", ["UPDATE representation SET body='x' WHERE id=%s", "DELETE FROM representation WHERE id=%s"])
def test_the_database_refuses_to_change_a_text(conn, store, txt, rec, sql):
    r = import_file(conn, store, txt("დაცული " + sql[:6]), rec, by="T")
    with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
        conn.execute(sql, (r.main_representation_id,))
