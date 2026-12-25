"""Speech, narrative map, register of characters, relations and networks on stored texts. All texts were written for the tests."""
import random
import uuid

import pytest

from gtrdh import preprocess, study
from gtrdh.characters import cast
from gtrdh.importer import import_file
from gtrdh.metadata import ImportRecord
from gtrdh.narrative import units
from gtrdh.runs import Refused

pytestmark = pytest.mark.db
TEXT = """I

გიორგი მოვიდა სახლში და ნინო დაინახა.

- სად იყავი? - ჰკითხა ნინომ გიორგის.

- ტყეში ვიყავი დილიდან, - უთხრა გიორგიმ. - დავიღალე.

მეფემ არაფერი იცოდა ამის შესახებ.

II

მეორე დღეს გიორგი და ბექა ერთად წავიდნენ. თურმე ბექა გიორგის ძმა იყო.

- წავიდეთ! - დაიძახა ბექამ.

ნინოს შვილი სახლში დარჩა. ბექასა და გიორგის ჩხუბი მოუვიდათ."""
CAST = {"characters": [{"name": "გიორგი", "titles": ["მეფე"]}, {"name": "ნინო"}, {"name": "ბექა", "titles": ["მეფე"], "role": "ძმა"}],
        "relations": [{"from": "ბექა", "to": "გიორგი", "type": "family", "detail": "ძმა", "passage": "ბექა გიორგის ძმა იყო", "certainty": "certain", "during": "II"},
                      {"from": "ბექა", "to": "გიორგი", "type": "conflict", "passage": "ბექასა და გიორგის ჩხუბი მოუვიდათ"}]}


@pytest.fixture
def add(conn, store, tmp_path, record):
    def go(text, title="ტექსტი", **rights):
        p = tmp_path / f"{uuid.uuid4().hex}.txt"
        p.write_text(text + "\n\n" + "ტ" + "".join(chr(0x10D0 + int(c, 16)) for c in uuid.uuid4().hex[:12]), encoding="utf-8")
        record["metadata"]["title"]["value"] = title
        record["rights"].update({"snippet_chars": 300, **rights})
        d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
        preprocess.tokenize_document(conn, d, "modern", by="T")
        return d
    return go


def body(conn, d):
    return conn.execute("SELECT r.body FROM representation r JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s", (d,)).fetchone()[0]


def go(conn, code, d, **p):
    return study.analyse(conn, code, documents=[d], by="T", params=p)


def test_speech_is_listed_by_place_and_counted_in_words(conn, add):
    d = add(TEXT)
    r = go(conn, "speech", d)
    b = body(conn, d)
    assert [b[s["start"]:s["end"]] for s in r.tables["speech"]] == ["სად იყავი?", "ტყეში ვიყავი დილიდან,", "დავიღალე.", "წავიდეთ!"]
    assert r.facts["turns"] == 3 and r.facts["words_in_speech"] == 7 and 0 < r.facts["share_of_words"] < 0.3 and r.facts["signs"] == {"dash": 4}


def test_divisions_keep_the_headings_apart_from_the_proposals(conn, add):
    r = go(conn, "divisions", add(TEXT), count=2)
    assert [c["heading"] for c in r.tables["headings"]] == ["I", "II"] and len(r.tables["proposed"]) == 2 and "reasons" in r.tables["proposed"][0]
    assert any("guess" in w for w in r.warnings)


def test_the_narrative_map_counts_the_narrator_apart_from_speech(conn, add):
    d = add(TEXT)
    s = units.add(conn, d, {"scheme": "order", "guideline": "ტესტი", "marks": [{"kind": "analepsis", "from": "თურმე ბექა", "to": "იყო."}]}, by="ანა")
    r = go(conn, "narrative", d, units="chapters", marks=str(s))
    a, b = r.tables["units"]
    assert (a["title"], a["turns"], b["turns"]) == ("I", 2, 1) and b["evidential"] == 1 and b["time"] == 1 and a["time"] == 0 and a["speech_share"] > b["speech_share"]
    assert b["marks"] == {f"{s}:order": {"analepsis": pytest.approx(5 / b["words"], abs=0.001)}} and a["marks"] == {}
    assert r.facts["units"] == "chapters" and study.repeat(conn, r.run_id, by="T").same


def test_units_can_be_equal_parts_or_a_set_made_by_a_person(conn, add):
    d = add(TEXT)
    assert len(go(conn, "narrative", d, units="parts:3").tables["units"]) == 3
    s = units.add(conn, d, {"scheme": "parts", "guideline": "ტესტი", "marks": [{"kind": "scene", "start": 0}, {"kind": "scene", "from": "მეორე დღეს"}]}, by="ანა")
    assert len(go(conn, "narrative", d, units=f"set:{s}").tables["units"]) == 2
    with pytest.raises(Refused, match="another text"):
        go(conn, "narrative", add(TEXT), units=f"set:{s}")


def test_name_candidates_come_from_the_text_and_a_comparison_corpus(conn, add):
    r1 = random.Random(4)
    common = ["სახლი", "სახლმა", "კაცი", "კაცმა", "მოვიდა", "უთხრა", "ნახა", "კარგი", "დიდი"]
    c = "c" + uuid.uuid4().hex
    study.corpus_create(conn, c, purpose="t", sampling_frame="t")
    for _ in range(2):
        study.corpus_add(conn, c, add(" ".join(r1.choice(common) for _ in range(400))), role="reference", labels={})
    study.corpus_freeze(conn, c)
    d = add("ანზორმა უთხრა კაცმა ნახა ანზორი დიდი სახლი მოვიდა ანზორს კარგი კაცი. " * 5)
    r = study.analyse(conn, "names", corpus=c, disputed=d, by="T")
    assert [x["name"] for x in r.tables["candidates"]] == ["ანზორი"] and r.tables["candidates"][0]["log_ratio"] > 5
    assert "ანზორი" in [x["name"] for x in go(conn, "names", d).tables["candidates"]]


def test_the_register_finds_mentions_and_leaves_a_shared_title_open(conn, add):
    d = add(TEXT)
    r = cast.add(conn, d, CAST, by="ანა")
    assert r["mentions"] == {"გიორგი": 6, "ნინო": 3, "ბექა": 4} and r["open_mentions"] == {"მეფე": 1}
    assert conn.execute("SELECT count(*), min(candidates) FROM mention WHERE run_id=%s AND entity_id IS NULL", (r["run_id"],)).fetchone() == (1, ["ბექა", "გიორგი"])
    again = cast.add(conn, d, CAST, by="ანა")
    assert len(cast.relations(conn, d)) == 2 and again["mentions"] == r["mentions"]


@pytest.mark.parametrize("change,why", [({"type": "together"}, "together"), ({"passage": None}, "passage"), ({"to": "ვაჟა"}, "ვაჟა"), ({"passage": "ასეთი ადგილი არ არის"}, "not found")])
def test_a_relation_without_type_passage_or_person_is_refused(conn, add, change, why):
    with pytest.raises(Refused, match=why):
        cast.add(conn, add(TEXT), {**CAST, "relations": [{**CAST["relations"][0], **change}]}, by="ანა")


def test_relations_may_contradict_each_other_and_are_confirmed_by_a_person(conn, add):
    d = add(TEXT)
    cast.add(conn, d, CAST, by="ანა")
    a, b = cast.relations(conn, d)
    assert (a["type"], b["type"], a["status"], a["during"], a["certainty"]) == ("family", "conflict", "proposed", "II", "certain") and a["passages"][0]["quote"] == "ბექა გიორგის ძმა იყო"
    cast.review(conn, a["id"], "confirmed", by="ბექა")
    assert [r["status"] for r in cast.relations(conn, d)] == ["confirmed", "proposed"]


def test_characters_with_speech_and_change_over_the_chapters(conn, add):
    d = add(TEXT)
    cast.add(conn, d, CAST, by="ანა")
    r = go(conn, "characters", d)
    x = {c["character"]: c for c in r.tables["characters"]}
    assert (x["გიორგი"]["mentions"], x["გიორგი"]["by_unit"], x["ბექა"]["by_unit"]) == (6, [3, 3], [0, 4])
    assert (x["ნინო"]["turns"], x["გიორგი"]["turns"], x["ბექა"]["turns"]) == (1, 1, 1) and x["გიორგი"]["words_spoken"] == 4 and x["ნინო"]["spoken_to"] == 0
    assert [(t["from"], t["to"], t["turns"]) for t in r.tables["talk"]] == [("ნინო", "გიორგი", 1)]
    assert r.facts["open_mentions"] == 1 and r.facts["turns_without_speaker"] == 0 and any("pronoun" in w for w in r.warnings)


def test_kinship_is_proposed_with_its_place(conn, add):
    d = add(TEXT)
    cast.add(conn, d, CAST, by="ანა")
    r = go(conn, "kinship", d)
    b = body(conn, d)
    assert [(x["person"], x["word"], x["other"], b[x["start"]:x["end"]]) for x in r.tables["proposed"]] == [("გიორგი", "ძმა", "ბექა", "ბექა გიორგის ძმა"), ("ნინო", "შვილი", None, "ნინოს შვილი")]


def test_a_network_is_shown_for_two_definitions_of_together(conn, add):
    d = add(TEXT)
    cast.add(conn, d, CAST, by="ანა")
    r = go(conn, "network", d, together="paragraphs,chapters", min_mentions=1)
    p = {(x["unit"], *x["pair"]): x["together"] for x in r.tables["pairs"]}
    assert p["paragraphs", "ბექა", "გიორგი"] == 2 and p["chapters", "ბექა", "ნინო"] == 1 and ("paragraphs", "ბექა", "ნინო") in p
    assert {x["unit"] for x in r.tables["characters"]} == {"paragraphs", "chapters"} and {tuple(x["pair"]): x["by_slice"] for x in r.tables["over_time"]}["ბექა", "გიორგი"] == [0, 2]
    assert any("table" in w for w in r.warnings) and any("friendship" in w for w in r.warnings)
    b = study.repeat(conn, r.run_id, by="T")
    cast.add(conn, d, {"characters": [{"name": "გიორგი"}]}, by="ანა")
    assert b.same and study.repeat(conn, r.run_id, by="T").same                # a new register does not change an old run


def test_a_network_needs_a_register(conn, add):
    with pytest.raises(Refused, match="gtrdh cast"):
        go(conn, "network", add(TEXT))


def test_grammar_is_counted_with_what_is_not_known(conn, add, tmp_path):
    d = add("კაცი მოვიდა. კაცი წავიდა.")
    f = tmp_path / "a.conllu"
    f.write_text("1\tკაცი\tკაცი\tNOUN\t_\tCase=Nom\t0\troot\t_\t_\n2\tმოვიდა\tმოსვლა\tVERB\t_\tMood=Ind\t1\tconj\t_\t_\n\n", encoding="utf-8")
    preprocess.annotate_attested(conn, d, [f], convention="t", by="T", guess=False)
    r = go(conn, "grammar", d)
    t = {(x["feature"], x["value"]): x for x in r.tables["grammar"]}
    assert t["Case", "Nom"]["count"] == 2 and t["part of speech", "VERB"]["count"] == 1 and r.facts["words_without_reading"] == 2 and any("draft" in w for w in r.warnings)


def test_drawings_need_the_right_to_export(conn, add, tmp_path):
    from gtrdh import drawing
    for may in (True, False):
        d = add(TEXT, may_export_derived=may)
        cast.add(conn, d, CAST, by="ანა")
        for code, p in (("narrative", {"units": "chapters"}), ("network", {"min_mentions": 1})):
            run, out = go(conn, code, d, **p).run_id, tmp_path / f"{code}-{may}.svg"
            if may:
                drawing.write(conn, run, out)
                assert out.read_text(encoding="utf-8").startswith("<svg") and ("გიორგი" in out.read_text(encoding="utf-8")) == (code == "network")
            else:
                with pytest.raises(Refused, match="export"):
                    drawing.write(conn, run, out)


def test_in_old_georgian_a_name_speaks_without_an_ending(conn, store, tmp_path, record):
    p = tmp_path / "o.txt"
    p.write_text("მაშინ ჰრქუა შუშანიკ ვარსქენს: “არა მივიდე შენ თანა ამიერითგან”. და ჰრქუა მას ვარსქენ: “მოვედ სახიდ შენდა ადრე”. " + uuid.uuid4().hex, encoding="utf-8")
    d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
    preprocess.tokenize_document(conn, d, "old", by="T")
    cast.add(conn, d, {"characters": [{"name": "შუშანიკ"}, {"name": "ვარსქენ"}]}, by="T")
    r = go(conn, "characters", d)
    assert [(x["from"], x["to"]) for x in r.tables["talk"]] == [("შუშანიკ", "ვარსქენ")] and {x["character"]: x["turns"] for x in r.tables["characters"]} == {"შუშანიკ": 1, "ვარსქენ": 1}
