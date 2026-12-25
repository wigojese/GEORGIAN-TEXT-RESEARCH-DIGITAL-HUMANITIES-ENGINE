"""A text that must go (withdrawn rights, a mistake) goes with everything that quotes it. Other texts and work on them stay."""
import random

import pytest

from gtrdh import claims, deletion, importer, study
from gtrdh.runs import Refused
from gtrdh.themes import links
from tests.integration.test_themes import add, two  # noqa: F401
from tests.unit.test_reuse import invented

pytestmark = pytest.mark.db
SECRET = "ჭიკჭიკებდნენ"


def traces(conn, word):
    """Every text or JSON column of the whole database that still holds the word."""
    cols = conn.execute("SELECT c.table_name, c.column_name FROM information_schema.columns c JOIN information_schema.tables t USING (table_schema, table_name) WHERE c.table_schema='public' AND t.table_type='BASE TABLE' AND c.data_type IN ('text','jsonb','ARRAY')").fetchall()
    return [f"{t}.{c}" for t, c in cols if conn.execute(f'SELECT EXISTS (SELECT 1 FROM "{t}" WHERE "{c}"::text LIKE %s)', (f"%{word}%",)).fetchone()[0]]


def test_nothing_of_the_text_stays(conn, store, add, two):  # noqa: F811
    a, b = two()
    gone = add(f"{SECRET} ჩიტები ბაღში. " * 40)
    study.corpus_create(conn, "სამი", purpose="p", sampling_frame="f")
    for d in (a, b, gone):
        study.corpus_add(conn, "სამი", d, role="reference", labels={})
    study.corpus_freeze(conn, "სამი")
    study.analyse(conn, "words", by="T", corpus="სამი")
    kept_run = study.analyse(conn, "words", by="T", documents=[a]).run_id
    study.analyse(conn, "word", by="T", documents=[gone, a], params={"word": SECRET})
    shared = study.analyse(conn, "reuse", by="T", documents=[a, b, gone]).run_id
    link = links.keep(conn, shared, 1, by="T")
    c1 = claims.add(conn, {"statement": f"{SECRET} მეორდება", "category": "textual_passage", "limitations": "x", "alternatives": "y", "evidence": [{"document": gone, "from": f"{SECRET} ჩიტები", "nth": 1, "to": "ბაღში"}]}, by="T")
    assert traces(conn, SECRET)
    files, missing = store.all(), importer.verify(conn, store)      # texts of other tests have stores of their own

    plan = deletion.plan(conn, gone)
    assert plan["document"] == gone and plan["claims"] == [c1] and len(plan["runs"]) >= 3 and "სამი" in plan["corpora"]
    assert traces(conn, SECRET), "a plan changes nothing"

    done = deletion.delete(conn, store, gone, by="ანა", reason="the rights were withdrawn")
    assert traces(conn, SECRET) == []
    assert len(store.all()) == len(files) - 1
    assert importer.verify(conn, store) == missing
    # what belongs to the others stays
    assert conn.execute("SELECT count(*) FROM document WHERE id = ANY(%s)", ([a, b],)).fetchone()[0] == 2
    assert conn.execute("SELECT status FROM text_link WHERE id=%s", (link,)).fetchone()
    assert study.repeat(conn, kept_run, by="T").same
    # the deletion itself is on record, without the title or the words
    note = conn.execute("SELECT parameters FROM analysis_run WHERE id=%s", (done["run"],)).fetchone()[0]
    assert note["document"] == gone and note["reason"] == "the rights were withdrawn"
    # and the protection of stored texts is on again
    with pytest.raises(Exception, match="immutable|never|change"):
        conn.execute("DELETE FROM representation")


def test_a_witness_goes_alone_and_its_work_stays(conn, store, add):  # noqa: F811
    from gtrdh.editing import witnesses
    text = " ".join(invented(random.Random(3), 300)())
    a, b, c = add(text), add(text), add(text)
    witnesses.add(conn, {"work": "თხზულება", "source": "გამოცემის შესავალი", "witnesses": [{"document": d, "siglum": s, "kind": "manuscript"} for d, s in ((a, "A"), (b, "B"), (c, "C"))]}, by="T")
    deletion.delete(conn, store, b, by="T", reason="twice in the store")
    assert conn.execute("SELECT count(DISTINCT e.work_id) FROM document d JOIN witness w ON w.id=d.witness_id JOIN expression e ON e.id=w.expression_id WHERE d.id = ANY(%s)", ([a, c],)).fetchone()[0] == 1
    assert study.analyse(conn, "collation", by="T", documents=[a, c]).run_id


def test_a_file_that_holds_other_texts_too_stays_and_the_plan_says_so(conn, store, record, tmp_path):
    from gtrdh.importer import import_file
    from gtrdh.metadata import ImportRecord
    p = tmp_path / "ორი.md"
    p.write_text("# პირველი\n\nერთი კაცი.\n\n# მეორე\n\nსხვა კაცი.\n", encoding="utf-8")
    a, b = (import_file(conn, store, p, ImportRecord.model_validate(record), by="T", section=x).document_id for x in ("პირველი", "მეორე"))
    assert deletion.plan(conn, a)["shared_files"] == 1 and deletion.plan(conn, a)["files"] == 0
    before = store.all()
    deletion.delete(conn, store, a, by="T", reason="r")
    assert store.all() == before and deletion.plan(conn, b)["files"] == 1


def test_deletion_needs_a_person_a_reason_and_a_document(conn, store, add):  # noqa: F811
    d = add("ერთი კაცი იყო.")
    for kw in ({"by": "T", "reason": " "}, {"by": "", "reason": "r"}):
        with pytest.raises(Refused):
            deletion.delete(conn, store, d, **kw)
    with pytest.raises(Refused):
        deletion.plan(conn, 10**9)
