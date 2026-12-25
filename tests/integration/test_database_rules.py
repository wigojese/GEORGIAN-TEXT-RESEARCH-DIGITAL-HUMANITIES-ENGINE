"""Rules the database keeps whatever program writes to it. Ported from the Phase 3 schema check."""
import json

import psycopg
import pytest

from gtrdh.importer import import_file
from gtrdh.metadata import ImportRecord

pytestmark = pytest.mark.db
LINE = "ძალითა მით ძლიერითა"


@pytest.fixture
def text(conn, store, tmp_path, record):
    """An imported text of this test alone. Returns its layer id and a helper that runs one statement."""
    import uuid
    p = tmp_path / "t.txt"
    p.write_text(f"{LINE} {uuid.uuid4().hex}", encoding="utf-8")
    r = import_file(conn, store, p, ImportRecord.model_validate(record), by="Tester")

    def one(sql, *args):
        row = conn.execute(sql, args)
        return row.fetchone()[0] if row.description else None
    return r.main_representation_id, one


def refused(conn, needle, sql, *args):
    with pytest.raises(psycopg.Error, match=needle), conn.transaction():
        conn.execute(sql, args)


def test_words_and_quotations_must_match_the_text(conn, text):
    rep, one = text
    run = one("SELECT run_id FROM representation WHERE id = %s", rep)
    division = one("INSERT INTO segment_set (representation_id, scheme, scheme_version, origin, run_id) VALUES (%s, 's', '1', 'B_measurement', %s) RETURNING id", rep, run)
    tz = one("INSERT INTO tokenization (representation_id, rules, rules_version, stage, sentence_set_id, run_id) VALUES (%s, 'r', '1', 'old', %s, %s) RETURNING id", rep, division, run)
    one("INSERT INTO token (tokenization_id, kind, representation_id, ord, start_pos, end_pos, form) VALUES (%s, 'word', %s, 1, 0, 6, 'ძალითა')", tz, rep)
    refused(conn, "does not match", "INSERT INTO token (tokenization_id, kind, representation_id, ord, start_pos, end_pos, form) VALUES (%s, 'word', %s, 2, 1, 7, 'ძალითა')", tz, rep)
    refused(conn, "takes no new results", "INSERT INTO run_result (run_id, origin, kind) VALUES (%s, 'B_measurement', 'x')", run)
    one("INSERT INTO evidence (kind, representation_id, start_pos, end_pos, quote) VALUES ('text_span', %s, 7, 10, 'მით')", rep)
    refused(conn, "does not match the source", "INSERT INTO evidence (kind, representation_id, start_pos, end_pos, quote) VALUES ('text_span', %s, 7, 10, 'იგი')", rep)


def test_an_unread_publication_is_no_evidence(conn, text):
    _, one = text
    pub = one("INSERT INTO publication (bib_key, csl, consulted) VALUES (gen_random_uuid()::text, '{}', 'metadata_only') RETURNING id")
    refused(conn, "not consulted", "INSERT INTO evidence (kind, publication_id) VALUES ('publication', %s)", pub)


def test_a_model_proposal_needs_evidence_and_a_person(conn, text):
    rep, one = text
    person = one("INSERT INTO agent (kind, preferred_name) VALUES ('person', 'Reviewer') RETURNING id")
    method = one("INSERT INTO method (code, version, name, maturity, card) VALUES (gen_random_uuid()::text, '0', 'x', 'experimental', '{}') RETURNING id")
    model = one("INSERT INTO model (name, version, provider, is_external) VALUES (gen_random_uuid()::text, '0', 'test', true) RETURNING id")
    run = one("INSERT INTO analysis_run (method_id, model_id, question) VALUES (%s, %s, 'x') RETURNING id", method, model)
    refused(conn, "external service", "INSERT INTO run_input VALUES (%s, %s)", run, rep)
    refused(conn, "check constraint", "INSERT INTO claim (statement, origin) VALUES ('x', 'E_llm_interpretation')")
    claim = one("INSERT INTO claim (statement, origin, category, ai_assisted, run_id) VALUES ('x', 'E_llm_interpretation', 'textual_passage', true, %s) RETURNING id", run)
    refused(conn, "without supporting evidence", "UPDATE claim SET status = 'confirmed' WHERE id = %s", claim)
    ev = one("INSERT INTO evidence (kind, representation_id, start_pos, end_pos, quote) VALUES ('text_span', %s, 0, 6, 'ძალითა') RETURNING id", rep)
    one("INSERT INTO claim_evidence VALUES (%s, %s)", claim, ev)
    refused(conn, "human review", "UPDATE claim SET status = 'confirmed' WHERE id = %s", claim)
    one("INSERT INTO claim_review (claim_id, reviewer_id, decision) VALUES (%s, %s, 'confirmed')", claim, person)
    one("UPDATE claim SET status = 'confirmed' WHERE id = %s", claim)


def test_a_frozen_corpus_and_a_finished_run_do_not_change(conn, text):
    rep, one = text
    corpus = one("INSERT INTO corpus (name, purpose, sampling_frame) VALUES (gen_random_uuid()::text, 'x', 'x') RETURNING id")
    version = one("INSERT INTO corpus_version (corpus_id, version) VALUES (%s, '1') RETURNING id", corpus)
    one("UPDATE corpus_version SET frozen_at = now() WHERE id = %s", version)
    refused(conn, "frozen", "INSERT INTO corpus_member VALUES (%s, %s, 'reference')", version, rep)
    run = one("SELECT run_id FROM representation WHERE id = %s", rep)
    refused(conn, "final", "UPDATE analysis_run SET parameters = '{}' WHERE id = %s", run)


def test_two_schools_may_read_one_line_differently(conn, text):
    """Feet of a stress metre may cut a word, segments of the two-part school may not. Both are stored by character."""
    rep, one = text
    person = one("INSERT INTO agent (kind, preferred_name) VALUES ('person', 'Reader') RETURNING id")
    for scheme, parts in (("two-part", ["ძალითა", "მით ძლიერითა"]), ("stress-feet", ["ძალითა მით ძლი", "ერითა"])):
        s = one("INSERT INTO segment_set (representation_id, scheme, scheme_version, origin, annotator_id) VALUES (%s, %s, 'test', 'F_human_annotation', %s) RETURNING id", rep, scheme, person)
        for i, part in enumerate(parts, 1):
            at = LINE.index(part)
            one("INSERT INTO segment (segment_set_id, representation_id, kind, ord, start_pos, end_pos, value) VALUES (%s, %s, 'part', %s, %s, %s, %s)", s, rep, i, at, at + len(part),
                json.dumps({"syllables": sum(c in "აეიოუ" for c in part)}))
    got = dict(conn.execute("SELECT x.scheme, string_agg(s.value->>'syllables', '+' ORDER BY s.ord) FROM segment s JOIN segment_set x ON x.id = s.segment_set_id"
                            " WHERE x.representation_id = %s AND x.scheme IN ('two-part', 'stress-feet') GROUP BY 1", (rep,)).fetchall())
    assert got == {"two-part": "3+5", "stress-feet": "5+3"}


def test_collation_does_not_call_a_reading_an_omission(conn, text):
    _, one = text
    c = one("INSERT INTO collation_set (expression_id) VALUES ((SELECT min(id) FROM expression)) RETURNING id")
    e = one("INSERT INTO apparatus_entry (collation_id, ord) VALUES (%s, 1) RETURNING id", c)
    refused(conn, "check constraint", "INSERT INTO reading (entry_id, reading_text, variation) VALUES (%s, '', 'omission')", e)
