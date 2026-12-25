import json
import random
import uuid

import pytest

from gtrdh import preprocess, study
from gtrdh.importer import import_file
from gtrdh.metadata import ImportRecord
from gtrdh.runs import Refused

pytestmark = pytest.mark.db


@pytest.fixture
def add(conn, store, tmp_path, record):
    def go(text, title="ტექსტი", period="modern", normalize=None, **rights):
        p = tmp_path / f"{uuid.uuid4().hex}.txt"
        p.write_text(text, encoding="utf-8")
        record["metadata"]["title"]["value"] = title
        record["rights"].update(rights)
        d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
        if normalize:
            preprocess.normalize_document(conn, d, normalize, by="T")
        preprocess.tokenize_document(conn, d, period, by="T")
        return d
    return go


def nonce():
    """A word of Georgian letters that no other test uses."""
    return "ტ" + "".join(chr(0x10D0 + int(c, 16)) for c in uuid.uuid4().hex[:12])


def test_word_list_with_dispersion_over_the_parts_of_one_text(conn, add):
    text = "კაცი მოვიდა. კაცი წავიდა.\n\nქალი დარჩა. კაცი! "
    d = add(text + nonce())
    r = study.analyse(conn, "words", documents=[d], by="T")
    row = r.tables["words"][0]
    assert (row["word"], row["count"], row["first"], row["last"]) == ("კაცი", 3, 0, text.rfind("კაცი")) and row["per_10k"] == pytest.approx(10000 * 3 / 8)
    assert row["dp"] is not None and r.facts["parts"] == "8 equal parts of the text"
    assert conn.execute("SELECT status FROM analysis_run WHERE id=%s", (r.run_id,)).fetchone()[0] == "succeeded"


def test_a_repeated_run_gives_the_same_numbers_and_points_to_the_first(conn, add):
    d = add("ერთი ორი სამი ერთი. " * 30 + nonce())
    a = study.analyse(conn, "lexis", documents=[d], by="T", params={"window": 20})
    b = study.repeat(conn, a.run_id, by="T")
    assert b.same and conn.execute("SELECT repeats_run_id FROM analysis_run WHERE id=%s", (b.run_id,)).fetchone()[0] == a.run_id


def test_concordance_places_lead_to_the_original_and_rights_limit_the_context(conn, add):
    n = nonce()
    d = add(f"აქა ႣႠ {n} სხვა სიტყვა მოდის აქ.", period="old", normalize="historical-letters", snippet_chars=30)
    line = study.concordance(conn, n, documents=[d], context=5)["lines"][0]
    assert line["match"] == n and line["left"].endswith("და ") and len(line["left"] + line["match"] + line["right"]) <= 30
    body = conn.execute("SELECT r.body FROM representation r JOIN document_version v ON v.id=r.document_version_id WHERE v.document_id=%s AND r.layer='diplomatic'", (d,)).fetchone()[0]
    assert body[slice(*line["original_place"])] == n
    closed = add(f"ორი {n} ხუთი", snippet_chars=0)
    c = study.concordance(conn, n, documents=[closed])
    assert c["lines"][0]["left"] is None and c["lines"][0]["match"] is None and c["lines"][0]["place"] and "rights" in c["note"]


def test_all_spellings_of_a_word_are_found(conn, add):
    d = add("სიტყჳსა მის. სიტყუისა მის. სიტყვისა. სხუაჲ " + nonce(), period="old", may_show_full=True)
    assert len(study.concordance(conn, "სიტყვისა", documents=[d])["lines"]) == 1
    assert [x["match"] for x in study.concordance(conn, "სიტყვისა", documents=[d], any_spelling=True)["lines"]] == ["სიტყჳსა", "სიტყუისა", "სიტყვისა"]


def test_editorial_brackets_do_not_split_a_word_in_counts(conn, add):
    d = add("ქ(რისტ)ე ქრისტე " + nonce(), period="old")
    assert study.analyse(conn, "words", documents=[d], by="T").tables["words"][0]["count"] == 2


def test_lemma_counts_need_an_analysis_and_say_when_it_is_a_draft(conn, add, tmp_path):
    d = add("კაცი კაცისა კაცი " + nonce(), period="old")
    with pytest.raises(Refused, match="annotate"):
        study.analyse(conn, "words", documents=[d], by="T", params={"unit": "lemma"})
    f = tmp_path / "t.conllu"
    f.write_text("1\tკაცი\tკაცი\tNOUN\t_\t_\t0\troot\t_\t_\n2\tკაცისა\tკაცი\tNOUN\t_\t_\t1\tnmod\t_\t_\n\n", encoding="utf-8")
    preprocess.annotate_attested(conn, d, [f], convention="t", by="T")
    r = study.analyse(conn, "words", documents=[d], by="T", params={"unit": "lemma"})
    assert r.tables["words"][0]["word"] == "კაცი" and r.tables["words"][0]["count"] >= 3 and any("draft" in w for w in r.warnings)


@pytest.fixture
def authors(conn, add, request):
    """Three invented authors, four texts each. Every test has its own texts, the same in every run: with so few texts one changed word can turn "consistent" into "undecided"."""
    rng, vocabulary = random.Random(8), [chr(0x10D0 + i) + chr(0x10D0 + j) for i in range(6) for j in range(5)]
    name, docs = f"c-{uuid.uuid4().hex[:8]}", []
    study.corpus_create(conn, name, purpose="test", sampling_frame="invented")
    habits = {a: [rng.uniform(1, 5) for _ in vocabulary] for a in "XYZ"}

    words = random.Random(request.node.name)

    def text(a, n=1500):
        w = words.choices(vocabulary, habits[a], k=n)
        return " ".join(x + ("." if i % 12 == 11 else "") for i, x in enumerate(w))
    for a in "XYZ":
        for i in range(4):
            docs.append((add(text(a), f"{a}{i}"), a))
            study.corpus_add(conn, name, docs[-1][0], role="reference", labels={"author": a, "genre": "prose"})
    return name, docs, text, add


def test_a_corpus_is_frozen_with_its_word_division(conn, authors):
    name, docs, *_ = authors
    with pytest.raises(Refused, match="freeze"):
        study.analyse(conn, "style", corpus=name, by="T")
    study.corpus_freeze(conn, name)
    with pytest.raises(Refused, match="frozen"):
        study.corpus_add(conn, name, docs[0][0], role="reference", labels={})
    before = study.analyse(conn, "words", corpus=name, by="T")
    preprocess.tokenize_document(conn, docs[0][0], "old", by="T")
    assert study.analyse(conn, "words", corpus=name, by="T").tables == before.tables


def test_style_and_authorship_on_known_authors(conn, authors):
    name, docs, text, add = authors
    study.corpus_freeze(conn, name)
    s = study.analyse(conn, "style", corpus=name, by="T", params={"features": "words:1:30"})
    assert s.facts["agreement_with_author_groups"] == pytest.approx(1.0) and len(s.tables["distances"]) == 12 * 11 / 2
    assert s.facts["tree"].endswith(";")
    p = {"features": "words:1:30,characters:2:60", "iterations": 40, "permutations": 200}
    a = study.analyse(conn, "authorship", corpus=name, disputed=add(text("Y")), by="T", params=p)
    assert a.facts["outcome"] == "consistent" and a.facts["candidates"] == ["Y"]
    for key in ("comparison_corpus", "features", "algorithms", "validation", "alternative_explanations", "limitations", "statement"):
        assert a.facts[key]
    assert "wrote" not in a.facts["statement"] and a.tables["evidence"]
    kinds = dict(conn.execute("SELECT kind, origin::text FROM run_result WHERE run_id=%s", (a.run_id,)).fetchall())
    assert kinds["facts"] == "C_inference" and kinds["scores"] == "B_measurement"


def test_authorship_warns_of_short_old_texts(conn, authors):
    # The validation of Phase 13 showed how weak these are.
    name, _, text, add = authors
    study.corpus_freeze(conn, name)
    p = {"features": "words:1:30", "iterations": 5, "permutations": 20}
    short = lambda period: any("old texts under 5000 words" in w for w in study.analyse(conn, "authorship", corpus=name, disputed=add(text("Y"), period=period), by="T", params=p).warnings)
    assert short("old") and not short("modern")


def test_authorship_refuses_what_cannot_be_decided(conn, authors):
    name, docs, text, add = authors
    study.corpus_freeze(conn, name)
    with pytest.raises(Refused, match="1000 words"):
        study.analyse(conn, "authorship", corpus=name, disputed=add(text("Y", 300)), by="T")
    with pytest.raises(Refused, match="part of the comparison"):
        study.analyse(conn, "authorship", corpus=name, disputed=docs[0][0], by="T")


def test_keywords_between_groups(conn, authors):
    name, *_ = authors
    study.corpus_freeze(conn, name)
    r = study.analyse(conn, "keywords", corpus=name, by="T", params={"label": "author", "target": "X", "segment": 200})
    assert r.tables["keywords"] and any("not tested" in w for w in r.warnings)
    with pytest.raises(Refused, match="author"):
        study.analyse(conn, "keywords", corpus=name, by="T", params={"label": "author", "target": "nobody"})


def test_texts_of_one_author_have_one_vote_when_groups_are_not_authors(conn, add):
    # Validation of Phase 13: with one vote per text, groups of authors drawn by lot "differed" in 100 of 100 trials; with one vote per author in 1.
    name = f"c-{uuid.uuid4().hex[:8]}"
    study.corpus_create(conn, name, purpose="test", sampling_frame="invented")
    for i, (author, period) in enumerate([("ა", "old"), ("ა", "old"), ("უცნობი ავტორი", "old"), ("უცნობი ავტორი", "old"), (None, "old"), ("ბ", "new"), ("ბ", "new"), ("გ", "new")]):
        study.corpus_add(conn, name, add("ხმა კაცი ქარი " * 30 + nonce(), f"T{i}"), role="reference", labels={"period": period} | ({"author": author} if author else {}))
    study.corpus_freeze(conn, name)
    run = lambda **p: study.analyse(conn, "keywords", corpus=name, by="T", params={"segment": 20, **p})
    r = run(label="period", target="old")
    assert (r.facts["target_texts"], r.facts["comparison_texts"]) == (4, 2)       # unknown authors are not one person
    assert any("one vote" in w for w in r.warnings)
    every = run(label="period", target="old", one_vote_per="no")
    assert (every.facts["target_texts"], every.facts["comparison_texts"]) == (5, 3) and any("not independent" in w for w in every.warnings)
    assert run(label="author", target="ბ").facts["target_texts"] == 2             # the question is the author himself: his texts are the sample


def test_unknown_parameters_are_refused(conn, add):
    with pytest.raises(Refused, match="windw"):
        study.analyse(conn, "lexis", documents=[add("ა " + nonce())], by="T", params={"windw": 5})


def test_long_phrases_of_a_restricted_text_are_not_shown(conn, add):
    p = "ერთი გრძელი წინადადება რომელიც მეორდება ბევრჯერ"
    d = add(f"{p}. {p}. {nonce()}", snippet_chars=20)
    r = study.analyse(conn, "phrases", documents=[d], by="T")
    assert not r.tables["phrases"] and any("rights" in w for w in r.warnings)
    assert study.analyse(conn, "phrases", documents=[add(f"{p}. {p}. {nonce()}", may_show_full=True)], by="T").tables["phrases"][0]["phrase"] == p


def test_a_table_leaves_only_with_permission(conn, add, tmp_path):
    r = study.analyse(conn, "words", documents=[add("ა ბ " + nonce())], by="T")
    with pytest.raises(Refused, match="export"):
        study.export_csv(conn, r.run_id, tmp_path / "a.csv")
    r = study.analyse(conn, "words", documents=[add("ა ბ " + nonce(), may_export_derived=True)], by="T")
    study.export_csv(conn, r.run_id, tmp_path / "a.csv")
    assert (tmp_path / "a.csv").read_text(encoding="utf-8-sig").startswith("word,count")


def test_every_analysis_has_a_complete_method_card():
    for code, a in study.ANALYSES.items():
        assert all(a.method.card.values()) and a.method.code == code and json.dumps(a.defaults)


def test_a_word_profile_gives_its_readings_and_how_sure_they_are(conn, add, tmp_path):
    d = add("კაცი კაცისა ვიდა " + nonce(), period="old")
    f = tmp_path / "t.conllu"
    f.write_text("1\tკაცი\tკაცი\tNOUN\t_\tCase=Nom\t0\troot\t_\t_\n\n", encoding="utf-8")
    assert study.analyse(conn, "word", documents=[d], by="T", params={"word": "კაცი"}).facts["readings"] == []
    preprocess.annotate_attested(conn, d, [f], convention="t", by="T")
    r = study.analyse(conn, "word", documents=[d], by="T", params={"word": "კაცი"})
    assert r.facts["readings"] == [{"lemma": "კაცი", "upos": "NOUN", "feats": {"Case": "Nom"}, "basis": "attested", "draft": True, "count": 1}]


def test_repeat_uses_the_lemmas_of_the_first_run(conn, add, tmp_path):
    d = add("კაცი კაცისა " + nonce(), period="old")
    a, b = tmp_path / "a.conllu", tmp_path / "b.conllu"
    a.write_text("1\tკაცი\tკაცი\tNOUN\t_\t_\t0\troot\t_\t_\n\n", encoding="utf-8")
    b.write_text("1\tკაცი\tსხუაჲ\tNOUN\t_\t_\t0\troot\t_\t_\n\n", encoding="utf-8")
    preprocess.annotate_attested(conn, d, [a], convention="t", by="T")
    first = study.analyse(conn, "words", documents=[d], by="T", params={"unit": "lemma"})
    preprocess.annotate_attested(conn, d, [b], convention="t", by="T")
    assert study.repeat(conn, first.run_id, by="T").same
    assert study.analyse(conn, "words", documents=[d], by="T", params={"unit": "lemma"}).tables != first.tables


def test_one_division_of_a_text_can_be_studied_alone(conn, store, tmp_path, record):
    p = tmp_path / "d.xml"
    n = nonce()
    p.write_text(f'<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body><div><p>ერთი ერთი {n}</p></div><div><p>ორი ერთი</p></div></body></text></TEI>', encoding="utf-8")
    d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
    preprocess.tokenize_document(conn, d, "modern", by="T")
    r = study.analyse(conn, "word", documents=[d], by="T", params={"word": "ერთი"})
    assert r.facts["by_part"] == [2, 1]
    assert study.analyse(conn, "word", documents=[d], by="T", params={"word": "ერთი", "division": 2}).facts["count"] == 1
    with pytest.raises(Refused, match="2 divisions"):
        study.analyse(conn, "word", documents=[d], by="T", params={"word": "ერთი", "division": 3})


def test_layers_can_be_compared(conn, add):
    d = add("ႣႠ კაცი " + nonce(), period="old", normalize="historical-letters", snippet_chars=30)
    r = preprocess.compare_layers(conn, d)
    assert r["changes"][0] == {"rule": "mkhedruli", "original": "ႣႠ", "normalized": "და", "original_place": [0, 2], "place": [0, 2]} and r["total"] == 1
    hidden = preprocess.compare_layers(conn, add("ႣႠ " + nonce(), period="old", normalize="historical-letters", snippet_chars=0))
    assert hidden["changes"][0]["original"] is None


def test_verse_is_measured_stanza_by_stanza_and_prose_is_refused(conn, add):
    from tests.unit.test_verse import HIGH, LOW
    body = "\n\n".join(f"{i + 1}\n" + "\n".join(HIGH if i % 3 else LOW) for i in range(9)) + "\n\n" + nonce()
    d = add(body, title="ლექსი")
    r = study.analyse(conn, "verse", documents=[d], by="T")
    first, second = r.tables["stanzas"][:2]
    assert (first["kind"], first["rhyme"], first["syllables"]) == ("low", "ერითა", [16, 16, 16, 16]) and second["kind"] == "high"
    assert body[first["start"]:].startswith(LOW[0]) and first["number"] == 1
    assert r.facts["stanzas"] == 9 and r.facts["one_kind"] == 1.0 and r.facts["by_chance"] < 0.5
    assert {x["kind"]: x["stanzas"] for x in r.tables["kinds"]} == {"high": 6, "low": 3}
    assert r.tables["rhymes"][0]["rhyme"] == "ილი" and r.tables["rhymes"][0]["stanzas"] == 6
    with pytest.raises(Refused, match="No stanzas"):
        study.analyse(conn, "verse", documents=[add("ერთი აბზაცი პროზისა. " + nonce())], by="T")
