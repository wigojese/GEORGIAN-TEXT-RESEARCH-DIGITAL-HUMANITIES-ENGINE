import json
import uuid

import pytest

from gtrdh import preprocess
from gtrdh.importer import import_file
from gtrdh.linguistic import udpipe
from gtrdh.metadata import ImportRecord
from gtrdh.runs import Refused

pytestmark = pytest.mark.db
CONLLU = """# sent_id = {0}-1
# text = ამისთჳსცა მოვიდა კაცი.
1-2\tამისთჳსცა\t_\t_\t_\t_\t_\t_\t_\t_
1\tამის\tესე\tPRON\t_\tCase=Gen\t3\tobl\t_\t_
2\tთჳსცა\tთჳს\tADP\t_\t_\t1\tcase\t_\t_
3\tმოვიდა\tმოსვლა\tVERB\t_\t_\t0\troot\t_\t_
4\tკაცი\tკაცი\tNOUN\t_\tCase=Nom\t3\tnsubj\t_\tSpaceAfter=No
5\t.\t.\tPUNCT\t_\t_\t3\tpunct\t_\t_

"""


@pytest.fixture
def imported(conn, store, tmp_path, record):
    def go(text, name="t.txt", **rights):
        p = tmp_path / name
        p.write_text(text, encoding="utf-8")
        record["rights"].update(rights)
        return import_file(conn, store, p, ImportRecord.model_validate(record), by="Tester")
    return go


@pytest.fixture
def unique():
    import uuid
    return uuid.uuid4().hex[:8]


def test_normalizing_adds_a_layer_and_leaves_the_original(conn, imported, unique):
    doc = imported(f"ႱႨႲႷႭჃႠჲ  პირველი.\n\nმეორე ab\u00ad {unique}")
    before = conn.execute("SELECT body FROM representation WHERE id=%s", (doc.main_representation_id,)).fetchone()
    n = preprocess.normalize_document(conn, doc.document_id, "historical-letters", by="Tester")
    body, layer, variant, parent = conn.execute("SELECT body, layer::text, variant, derived_from_id FROM representation WHERE id=%s", (n.representation_id,)).fetchone()
    assert body.startswith("სიტყოჳაჲ პირველი.\n\nმეორე ab ") and (layer, variant, parent) == ("normalized", "historical-letters@1:diplomatic", doc.main_representation_id)
    assert conn.execute("SELECT body FROM representation WHERE id=%s", (doc.main_representation_id,)).fetchone() == before
    assert {c["rule"] for c in n.changes} == {"mkhedruli", "whitespace", "invisible"}
    paragraphs = conn.execute("SELECT start_pos, end_pos FROM segment WHERE representation_id=%s AND kind='paragraph' ORDER BY ord", (n.representation_id,)).fetchall()
    assert body[slice(*paragraphs[0])] == "სიტყოჳაჲ პირველი." and body[slice(*paragraphs[1])].startswith("მეორე")
    with pytest.raises(Refused, match="already"):
        preprocess.normalize_document(conn, doc.document_id, "historical-letters", by="Tester")


def test_a_changed_profile_needs_a_new_version(conn, imported, unique, tmp_path):
    doc = imported(f"ჴმაჲ {unique}")
    p = tmp_path / "p.yaml"
    form = "{{name: p{0}, version: '1', purpose: t, stages: [old], layer: analytical, rules: [{{id: a, find: ჴ, replace: {1}}}]}}"
    p.write_text(form.format(unique, "ხ"), encoding="utf-8")
    preprocess.normalize_document(conn, doc.document_id, str(p), by="T")
    p.write_text(form.format(unique, "ქ"), encoding="utf-8")
    with pytest.raises(Refused, match="version"):
        preprocess.normalize_document(conn, imported(f"ჴელი {unique}").document_id, str(p), by="T")


def test_words_and_sentences_are_stored_with_their_places(conn, imported, unique):
    doc = imported(f"სათაური {unique}\n\nრომელი-იგი მოვიდა. მერე წავიდა!")
    t = preprocess.tokenize_document(conn, doc.document_id, "old", by="T")
    rows = conn.execute("SELECT form, kind, start_pos, end_pos, sentence_id FROM token WHERE tokenization_id=%s ORDER BY ord", (t.tokenization_id,)).fetchall()
    assert [r[0] for r in rows][-6:] == ["რომელი-იგი", "მოვიდა", ".", "მერე", "წავიდა", "!"]
    assert len({r[4] for r in rows}) == t.sentences == 3 and t.tokens == len(rows)
    again = preprocess.tokenize_document(conn, doc.document_id, "modern", by="T")
    assert again.tokenization_id != t.tokenization_id                      # both divisions stay


def test_the_newest_prepared_layer_is_used_and_named(conn, imported, unique):
    doc = imported(f"ႣႠ {unique}")
    n = preprocess.normalize_document(conn, doc.document_id, "historical-letters", by="T")
    assert preprocess.tokenize_document(conn, doc.document_id, "old", by="T").representation_id == n.representation_id
    assert preprocess.tokenize_document(conn, doc.document_id, "old", by="T", layer="diplomatic").representation_id == doc.main_representation_id


def test_a_search_layer_is_used_only_when_asked_for(conn, imported, unique):
    doc = imported(f"ჩუენ {unique}")
    s = preprocess.normalize_document(conn, doc.document_id, "old-search", by="T")
    assert preprocess.tokenize_document(conn, doc.document_id, "old", by="T").representation_id == doc.main_representation_id
    assert preprocess.tokenize_document(conn, doc.document_id, "old", by="T", layer="analytical").representation_id == s.representation_id


def test_treebank_analyses_come_in_with_the_text(conn, store, imported, unique):
    doc = imported(CONLLU.format(unique), "t.conllu")
    a = preprocess.annotate_from_treebank(conn, store, doc.document_id, "old", convention="test", by="T")
    rows = conn.execute("""SELECT t.form, x.part, x.part_form, l.lemma, x.upos, x.feats, x.basis FROM token t JOIN token_analysis x ON x.token_id=t.id LEFT JOIN lemma l ON l.id=x.lemma_id
        WHERE x.annotation_set_id=%s ORDER BY t.ord, x.part""", (a.annotation_set_id,)).fetchall()
    assert rows[:3] == [("ამისთჳსცა", 1, "ამის", "ესე", "PRON", {"Case": "Gen"}, "source"), ("ამისთჳსცა", 2, "თჳსცა", "თჳს", "ADP", None, "source"), ("მოვიდა", 1, None, "მოსვლა", "VERB", None, "source")]
    dep = conn.execute("SELECT count(*), count(head_token_id) FROM dependency WHERE annotation_set_id=%s", (a.annotation_set_id,)).fetchone()
    assert dep == (5, 4)
    with pytest.raises(Refused, match="not a treebank"):
        preprocess.annotate_from_treebank(conn, store, imported(f"ა {unique}").document_id, "old", convention="t", by="T")


def test_attested_forms_give_a_draft_with_alternatives(conn, imported, unique, tmp_path):
    f = tmp_path / "train.conllu"
    f.write_text(CONLLU.format("x") + "1\tკაცი\tკაცი\tADJ\t_\t_\t0\troot\t_\t_\n\n1\tსახლი\tსახლი\tNOUN\t_\t_\t0\troot\t_\t_\n\n", encoding="utf-8")
    doc = imported(f"ამისთჳსცა კაცი ხალხი ქჰქ {unique}")
    preprocess.tokenize_document(conn, doc.document_id, "old", by="T")
    a = preprocess.annotate_attested(conn, doc.document_id, [f], convention="test", by="T")
    rows = conn.execute("""SELECT t.form, x.part, x.alternative, l.lemma, x.upos, x.basis FROM token t JOIN token_analysis x ON x.token_id=t.id LEFT JOIN lemma l ON l.id=x.lemma_id
        WHERE x.annotation_set_id=%s ORDER BY t.ord, x.alternative, x.part""", (a.annotation_set_id,)).fetchall()
    assert [r for r in rows if r[0] == "კაცი"] == [("კაცი", 1, 1, "კაცი", "ADJ", "attested"), ("კაცი", 1, 2, "კაცი", "NOUN", "attested")]
    assert [r[1:4] for r in rows if r[0] == "ამისთჳსცა"] == [(1, 1, "ესე"), (2, 1, "თჳს")]
    assert next(r for r in rows if r[0] == "ხალხი")[5] == "guessed" and not [r for r in rows if r[0] == "ქჰქ"]
    assert conn.execute("SELECT is_draft, origin::text FROM annotation_set WHERE id=%s", (a.annotation_set_id,)).fetchone() == (True, "D_ml_prediction")
    assert a.without_reading >= 1


def test_nothing_is_sent_out_without_permission_and_the_answer_is_stored_with_it(conn, imported, unique):
    sent = []

    def fake(url, fields):
        sent.append(fields)
        words = [l for l in fields["data"].split("\n")]
        return json.dumps({"model": "georgian-x-1", "result": "\n".join(l.replace("\t_\t_\t_", "\tL\tNOUN\t_", 1) if l else "" for l in words)}).encode()

    closed = imported(f"კაცი {unique}.")
    preprocess.tokenize_document(conn, closed.document_id, "modern", by="T")
    with pytest.raises(Refused, match="external"):
        preprocess.annotate_udpipe(conn, closed.document_id, "georgian-x", convention="ud", by="T", post=fake)
    assert sent == []
    ok = imported(f"კაცი მოვიდა {unique}. მეორე.", may_send_external=True)
    preprocess.tokenize_document(conn, ok.document_id, "modern", by="T")
    a = preprocess.annotate_udpipe(conn, ok.document_id, "georgian-x", convention="ud", by="T", post=fake)
    assert conn.execute("SELECT count(*), min(basis) FROM token_analysis WHERE annotation_set_id=%s", (a.annotation_set_id,)).fetchone() == (conn.execute("SELECT count(*) FROM token WHERE tokenization_id=%s", (a.tokenization_id,)).fetchone()[0], "model")
    assert conn.execute("SELECT m.version FROM annotation_set s JOIN analysis_run r ON r.id=s.run_id JOIN model m ON m.id=r.model_id WHERE s.id=%s", (a.annotation_set_id,)).fetchone()[0] == "georgian-x-1"


def test_a_service_that_moves_word_borders_is_refused(conn, imported, unique):
    doc = imported(f"კაცი მოვიდა {unique}.", may_send_external=True)
    preprocess.tokenize_document(conn, doc.document_id, "modern", by="T")
    with pytest.raises(Refused, match="borders"):
        preprocess.annotate_udpipe(conn, doc.document_id, "m", convention="ud", by="T", post=lambda u, f: json.dumps({"model": "m", "result": "1\tსხვა\ta\tX\t_\t_\t_\t_\t_\t_\n\n"}).encode())
    assert conn.execute("SELECT status FROM analysis_run ORDER BY id DESC LIMIT 1").fetchone()[0] == "failed"


def test_long_text_goes_out_in_parts():
    calls = []

    def fake(url, fields):
        calls.append(fields["data"])
        return json.dumps({"model": "m", "result": fields["data"]}).encode()
    data = "1\tა" + "\t_" * 8 + "\n\n"
    out, model = udpipe.analyse(data * 9000, "m", post=fake)
    assert len(calls) > 1 and out == data * 9000 and model == "m"


def test_provenance_shows_the_whole_chain(conn, imported, unique):
    from gtrdh import provenance
    doc = imported(f"ႣႠ {unique}")
    n = preprocess.normalize_document(conn, doc.document_id, "historical-letters", by="T")
    p = provenance.export(conn, doc.document_id)
    assert f"gtrdh:run/{n.run_id}" in p["activity"]
    assert any(v == {"prov:activity": f"gtrdh:run/{n.run_id}", "prov:entity": f"gtrdh:representation/{doc.main_representation_id}"} for v in p["used"].values())


def test_a_whole_book_is_divided_in_seconds(conn, store, tmp_path, record):
    import time
    p = tmp_path / "book.txt"
    p.write_text(" ".join(f"სიტყვა{'აბგდ'[i % 4]} – „თქვა\u201d." for i in range(25_000)) + uuid.uuid4().hex, encoding="utf-8")
    start = time.monotonic()
    d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
    preprocess.normalize_document(conn, d, "modern", by="T")
    assert preprocess.tokenize_document(conn, d, "modern", by="T").words >= 50_000
    assert time.monotonic() - start < 20
