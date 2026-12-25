"""Marks, checked readings and claims made by people. All texts were written for the tests."""
import csv
import io
import uuid

import pytest

from gtrdh import claims, preprocess, readings, study
from gtrdh.importer import import_file
from gtrdh.metadata import ImportRecord
from gtrdh.narrative import units
from gtrdh.runs import Refused

pytestmark = pytest.mark.db
TEXT = "I\n\nგიორგი მოვიდა სახლში. კარი გააღო.\n\n- სად იყავი? - ჰკითხა ნინომ გიორგის.\n\nII\n\nმეორე დღეს გიორგი წავიდა. ნინო დარჩა სახლში."


@pytest.fixture
def add(conn, store, tmp_path, record):
    def go(text, **rights):
        p = tmp_path / f"{uuid.uuid4().hex}.txt"
        p.write_text(text + "\n\n" + "ტ" + "".join(chr(0x10D0 + int(c, 16)) for c in uuid.uuid4().hex[:12]), encoding="utf-8")
        record["rights"].update(rights)
        d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
        preprocess.tokenize_document(conn, d, "modern", by="T")
        return d
    return go


def marks(*m, scheme="tempo", **more):
    return {"scheme": scheme, "guideline": "ერთი მოქმედება ერთ ადგილას", "marks": list(m), **more}


def test_marks_are_placed_by_quotation_and_kept_as_a_set(conn, add):
    d = add(TEXT)
    s = units.add(conn, d, marks({"kind": "scene", "from": "გიორგი  მოვიდა", "to": "ნინომ გიორგის.", "note": "ერთი ოთახი"}, {"kind": "summary", "from": "მეორე დღეს"}), by="ანა")
    got = units.show(conn, s)
    body = conn.execute("SELECT r.body FROM segment_set s JOIN representation r ON r.id=s.representation_id WHERE s.id=%s", (s,)).fetchone()[0]
    assert (got["by"], got["scheme"], got["origin"]) == ("ანა", "tempo", "F_human_annotation")
    assert [(m["kind"], body[m["start"]:m["end"]].split()[0]) for m in got["marks"]] == [("scene", "გიორგი"), ("summary", "მეორე")]
    assert body[:got["marks"][0]["end"]].endswith("ნინომ გიორგის.") and got["marks"][1]["end"] == len(body) and got["marks"][0]["value"]["note"] == "ერთი ოთახი"


@pytest.mark.parametrize("m,why", [({"kind": "scene", "from": "გიორგი"}, "3 times"), ({"kind": "scene", "from": "არსად"}, "not found"), ({"kind": "battle", "from": "მეორე დღეს"}, "battle"), ({"kind": "scene"}, "from")])
def test_a_mark_that_cannot_be_placed_is_refused(conn, add, m, why):
    d = add(TEXT)
    with pytest.raises(Refused, match=why):
        units.add(conn, d, marks(m), by="ანა")


def test_two_readers_are_compared_and_neither_is_overwritten(conn, add):
    d = add(TEXT)
    a = units.add(conn, d, marks({"kind": "scene", "from": "I", "nth": 1}, {"kind": "summary", "from": "მეორე დღეს"}), by="ანა")
    b = units.add(conn, d, marks({"kind": "scene", "from": "I", "nth": 1}, {"kind": "summary", "from": "ნინო დარჩა"}), by="ბექა")
    r = units.compare(conn, a, b)
    assert 0 < r["kappa"] < 1 and 0.5 < r["same_label"] < 1 and r["borders_shared"] == 1 and r["borders"] == [2, 2]
    assert units.compare(conn, a, a)["kappa"] == 1 and len(units.sets(conn, d)) == 2


def test_a_template_offers_the_proposed_borders(conn, add):
    d = add(TEXT)
    t = units.template(conn, d, "parts")
    assert "scheme: parts" in t and "start: 0" in t and t.count("kind:") == 2


def test_checked_readings_make_a_new_set_and_keep_the_draft(conn, add, tmp_path):
    d = add("კაცი მოვიდა. კაცი წავიდა.")
    f = tmp_path / "a.conllu"
    f.write_text("1\tკაცი\tკაცა\tVERB\t_\t_\t0\troot\t_\t_\n2\tმოვიდა\tმოსვლა\tVERB\t_\tMood=Ind\t1\tconj\t_\t_\n\n", encoding="utf-8")
    preprocess.annotate_attested(conn, d, [f], convention="t", by="T", guess=False)
    rows = list(csv.DictReader(io.StringIO(readings.queue(conn, d)), delimiter="\t"))
    assert rows[0]["form"] == "კაცი" and rows[0]["count"] == "2" and rows[0]["lemma"] == "კაცა"
    rows[0].update(lemma="კაცი", upos="NOUN", feats="Case=Nom|Number=Sing", decision="changed")
    rows[1]["decision"] = "ok"
    out = tmp_path / "c.tsv"
    with open(out, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, rows[0], delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    r = readings.apply(conn, d, out, by="ანა")
    assert r["words_changed"] == 2 and r["words_confirmed"] + r["words_changed"] >= 3 and r["words_unchecked"] >= 1
    t = study.load(conn, preprocess.find_tokenization(conn, d)[0], lemmas="if-any")
    assert [w.lemma for w in t.words[:2]] == ["კაცი", "მოსვლა"] and t.words[0].reading == ("NOUN", {"Case": "Nom", "Number": "Sing"}, "person") and t.draft
    assert conn.execute("SELECT count(*) FROM human_correction c JOIN agent a ON a.id=c.corrected_by WHERE a.preferred_name='ანა' AND c.before->>'lemma'='კაცა'").fetchone()[0] == 2
    preprocess.annotate_attested(conn, d, [f], convention="t", by="T", guess=False)      # a later draft does not push the checked one aside
    assert study.load(conn, t.tokenization, lemmas="if-any").words[0].lemma == "კაცი"


def claim(d, **kw):
    return {"statement": "ტექსტში დიალოგი თხრობას ენაცვლება", "kind": "inference", "category": "textual_passage", "limitations": "მოკლე ტექსტი", "alternatives": "დიალოგი შეიძლება ჩანართი იყოს",
            "evidence": [{"document": d, "from": "- სად იყავი?", "to": "გიორგის.", "stance": "supports"}], **kw}


def test_an_interpretation_stands_on_passages_and_waits_for_a_person(conn, add):
    d = add(TEXT, snippet_chars=300)
    c = claims.add(conn, claim(d), by="ანა")
    r = claims.show(conn, c)
    assert r["status"] == "proposed" and r["evidence"][0]["quote"].startswith("- სად იყავი?") and r["origin"] == "C_inference" and [x["id"] for x in claims.listing(conn, d)] == [c]
    claims.review(conn, c, "confirmed", by="ბექა", note="წავიკითხე")
    assert claims.show(conn, c)["status"] == "confirmed" and claims.show(conn, c)["reviews"][0]["by"] == "ბექა"


@pytest.mark.parametrize("change,why", [({"evidence": []}, "evidence"), ({"limitations": ""}, "limitations"), ({"alternatives": None}, "alternatives")])
def test_a_claim_without_grounds_or_limits_is_refused(conn, add, change, why):
    with pytest.raises(Refused, match=why):
        claims.add(conn, claim(add(TEXT), **change), by="ანა")


def test_the_words_of_a_model_are_marked_and_need_rights(conn, add):
    ai = {"model": "claude-opus-5-6", "provider": "Anthropic", "external": True, "prompt": "რას ნიშნავს დიალოგი?"}
    with pytest.raises(Refused, match="external"):
        claims.add(conn, claim(add(TEXT, may_send_external=False), ai=ai), by="ანა")
    c = claims.add(conn, claim(add(TEXT, may_send_external=True), ai=ai), by="ანა")
    r = claims.show(conn, c)
    assert r["origin"] == "E_llm_interpretation" and r["ai_assisted"] and r["model"] == "claude-opus-5-6"


def test_a_publication_nobody_read_is_no_evidence(conn, add, tmp_path):
    bib = tmp_path / "b.bib"
    bib.write_text("@book{a,\n  title = {{A}},\n  note = {Status: METADATA VERIFIED, TEXT NOT READ},\n}\n\n@book{b,\n  title = {{B}},\n  note = {Status: READ IN PART. Read: ch. 1.},\n}\n", encoding="utf-8")
    d = add(TEXT)
    with pytest.raises(Refused, match="not consulted"):
        claims.add(conn, claim(d, evidence=[{"publication": "a", "locator": "p. 1"}]), by="ანა", bib=bib)
    c = claims.add(conn, claim(d, category="scholarly_publication", evidence=[{"publication": "b", "locator": "ch. 1"}]), by="ანა", bib=bib)
    assert claims.show(conn, c)["evidence"][0]["publication"] == "b"
