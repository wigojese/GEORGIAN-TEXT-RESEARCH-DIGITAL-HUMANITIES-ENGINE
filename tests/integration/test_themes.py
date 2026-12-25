import random

import pytest

from gtrdh import study
from gtrdh.runs import Refused
from gtrdh.themes import links, lists
from tests.unit.test_reuse import QUOTE, invented

pytestmark = pytest.mark.db


@pytest.fixture
def add(conn, store, tmp_path, record):
    import uuid

    from gtrdh import preprocess
    from gtrdh.importer import import_file
    from gtrdh.metadata import ImportRecord

    def go(text, **rights):
        p = tmp_path / f"{uuid.uuid4().hex}.txt"
        p.write_text(text + "\n" + "".join(chr(0x10D0 + int(c, 16)) for c in uuid.uuid4().hex[:14]), encoding="utf-8")
        record["rights"] = {**record["rights"], "may_show_full": True, **rights}
        d = import_file(conn, store, p, ImportRecord.model_validate(record), by="T").document_id
        preprocess.tokenize_document(conn, d, "old", by="T")
        return d
    return go


@pytest.fixture
def two(add):
    def go(**rights):
        text = invented(random.Random(4), 1500)
        a, b = text(), text()
        return add(" ".join(a[:500] + QUOTE + a[500:])), add(" ".join(b[:900] + QUOTE + b[900:]), **rights)
    return go


def test_a_shared_passage_leads_back_to_both_texts_and_becomes_a_link(conn, two):
    a, b = two()
    r = study.analyse(conn, "reuse", documents=[a, b], by="T")
    p, = r.tables["passages"]
    assert (p["document"], p["other_document"], p["class"]) == (a, b, "exact_quotation") and r.tables["texts"][0]["passages"] == 1
    shown, = links.passages(conn, r.run_id)
    assert shown["quote"] == shown["other_quote"] == " ".join(QUOTE)
    n = links.keep(conn, r.run_id, 1, by="T")
    x, = links.listing(conn, a)
    assert x["id"] == n and x["status"] == "proposed" and x["class"] == "exact_quotation" and x["b"]["document"] == b
    with pytest.raises(Refused, match="already"):
        links.keep(conn, r.run_id, 1, by="T")
    with pytest.raises(Refused, match="reason"):
        links.review(conn, n, "confirmed", by="T", direction="b_from_a")
    links.review(conn, n, "confirmed", by="T", direction="b_from_a", note="the second names the first")
    x, = links.listing(conn, b)
    assert x["status"] == "confirmed" and x["direction"] == "b_from_a"
    assert study.repeat(conn, r.run_id, by="T").same


def test_a_quotation_is_shown_only_as_far_as_the_rights_go(conn, two):
    a, b = two(may_show_full=False, snippet_chars=10)
    r = study.analyse(conn, "reuse", documents=[a, b], by="T")
    shown, = links.passages(conn, r.run_id)
    assert len(shown["other_quote"]) <= 11 and shown["quote"] == " ".join(QUOTE)


def test_a_borrowing_is_called_proven_only_by_a_person(conn, two):
    a, b = two()
    sheet = {"class": "demonstrable_borrowing", "a": {"document": a, "from": QUOTE[0], "to": QUOTE[3]}, "b": {"document": b, "from": QUOTE[0], "to": QUOTE[3]}, "note": "n"}
    with pytest.raises(Refused, match="language model"):
        links.add(conn, {**sheet, "ai": {"model": "m", "prompt": "p", "external": False}}, by="T")
    assert links.add(conn, sheet, by="T")


LIST = {"name": "test", "guideline": "for the test", "entries": [{"name": "მზე", "kind": "motif", "words": ["მზე*", "მზი*"]}, {"name": "ღამე", "words": ["ღამე*", "ღამი*"]}]}


def test_themes_are_counted_by_text_and_part_and_with_each_other(conn, add):
    d = add("\n\n".join(["მზე და ღამე ერთად. კაცი დგას. "] * 6 + ["ხე და წყალი მიდის აქ. "] * 6))
    with pytest.raises(Refused, match="list"):
        study.analyse(conn, "themes", documents=[d], by="T", params={"list": 999999})
    n = lists.add(conn, LIST, by="T")
    r = study.analyse(conn, "themes", documents=[d], by="T", params={"list": n, "together": "paragraphs"})
    by = {x["entry"]: x for x in r.tables["entries"]}
    assert by["მზე"]["count"] == 6 and by["ღამე"]["count"] == 6 and by["მზე"]["kind"] == "motif"
    t, = r.tables["together"]
    assert t["pair"] == ["მზე", "ღამე"] and t["together"] == 6 and len(r.tables["places"]) == 12
    assert study.repeat(conn, r.run_id, by="T").same
    lists.add(conn, {**LIST, "entries": LIST["entries"][:1]}, by="T")
    assert study.repeat(conn, r.run_id, by="T").same, "a newer list must not change an old run"


def test_topics_name_no_theme_and_say_when_one_text_makes_them(conn, add):
    from tests.unit.test_themes import corpus
    texts, _, _ = corpus()
    docs = [add(" ".join(t)) for t in texts]
    r = study.analyse(conn, "topics", documents=docs, by="T", params={"topics": 3, "stretch": 100, "min_texts": 2, "frequent": 10, "resamples": 2})
    assert len(r.tables["topics"]) == 3 and any("not a theme" in w for w in r.warnings)
    assert {x["document"] for x in r.tables["by_text"]} == set(docs)
    s = study.analyse(conn, "likeness", documents=docs[:4], by="T", params={"stretch": 100, "frequent": 10})
    assert s.tables["pairs"][0]["document"] != s.tables["pairs"][0]["other_document"] and any("meaning" in w for w in s.warnings)
