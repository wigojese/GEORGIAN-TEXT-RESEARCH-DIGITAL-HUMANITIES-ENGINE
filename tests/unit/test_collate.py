import random

import pytest

from gtrdh.editing import collate
from tests.unit.test_reuse import invented

A = "ხოლო წმიდამან შუშანიკ ჰრქუა მას და წარვიდა სახიდ თჳსა დიდითა სიხარულითა".split()


def classes(r):
    return [{x["text"]: (x["class"], x["witnesses"]) for x in e["readings"]} for e in r["entries"]]


def test_equal_witnesses_have_no_variants():
    r = collate.collate({"A": A, "B": A, "C": A})
    assert r["entries"] == [] and r["places"] == len(A)


@pytest.mark.parametrize("word, other, expected", [
    ("თჳსა", "თვისა", "orthographic"), ("წარვიდა", "წარვიდეს", "morphological"), ("სახიდ", "ტაძრად", "lexical"), ("წმიდამან", "წ~ნ", "abbreviation")])
def test_a_changed_word_gets_its_class(word, other, expected):
    b = [other if w == word else w for w in A]
    r = collate.collate({"A": A, "B": b, "C": A})
    e, = r["entries"]
    assert classes(r) == [{word: ("reference", ["A", "C"]), other: (expected, ["B"])}]
    assert A[e["readings"][0]["places"]["A"][0]] == word


def test_a_missing_phrase_is_one_place_and_not_called_an_omission():
    b = A[:4] + A[7:]
    r = collate.collate({"A": A, "B": b, "C": A})
    assert classes(r) == [{" ".join(A[4:7]): ("reference", ["A", "C"]), "": ("absent_here", ["B"])}]


def test_moved_words_are_found_as_order():
    b = A[:5] + ["სახიდ", "თჳსა", "და", "წარვიდა"] + A[9:]
    r = collate.collate({"A": A, "B": b, "C": A})
    moved = [x for e in r["entries"] for x in e["readings"] if x["class"] == "word_order"]
    assert len(r["entries"]) == 2 and moved and r["entries"][0]["moved_to"] == 2 and r["entries"][1]["moved_to"] == 1
    assert not [x for e in r["entries"] for x in e["readings"] if x["class"] in ("lexical", "absent_here")]


def test_another_word_division_is_spelling():
    a, b = "მოვილხენ თქვენ თანა საუბარითა".split(), "მოვილხენ თქვენთანა საუბარითა".split()
    assert classes(collate.collate({"A": a, "B": b})) == [{"თქვენ თანა": ("reference", ["A"]), "თქვენთანა": ("orthographic", ["B"])}]


def test_a_fragment_is_not_counted_as_missing_the_rest():
    r = collate.collate({"A": A * 1, "B": A, "C": A[3:8]})
    assert r["entries"] == [] and r["coverage"]["C"] == [3, 8]


def test_a_long_gap_is_reported_apart():
    text = invented(random.Random(1), 900)()[:900]
    r = collate.collate({"A": text, "B": text, "C": text[:300] + text[400:]})
    assert r["entries"] == [] and r["gaps"] == [{"witness": "C", "first": 300, "last": 399, "words": 100}]


def test_the_order_of_witnesses_does_not_change_what_differs():
    rng, text = random.Random(2), invented(random.Random(2), 800)()[:600]
    other = [w if rng.random() > 0.1 else w + "ა" for w in text]
    third = [w for w in text if rng.random() > 0.05]
    one = collate.collate({"A": text, "B": other, "C": third})
    two = collate.collate({"C": third, "B": other, "A": text})
    sets = lambda r: sorted(sorted((x["text"], tuple(sorted(x["witnesses"]))) for x in e["readings"]) for e in r["entries"])
    assert sets(one) == sets(two)


def test_every_witness_can_be_read_back():
    rng, text = random.Random(5), invented(random.Random(5), 800)()[:700]
    w = {s: [x for y in text if rng.random() > 0.06 for x in ([y] if rng.random() > 0.1 else [y, "ხოლო"])] for s in "ABCD"}
    r = collate.collate(w)
    for s in w:
        assert [c[s] for c in r["columns"] if s in c] == list(range(len(w[s])))


def test_agreement_counts_only_places_of_variation():
    b = [{"სახიდ": "ტაძრად", "თჳსა": "თვისა"}.get(w, w) for w in A]
    r = collate.collate({"A": A, "B": b, "C": b})
    t = {(x["a"], x["b"]): x for x in r["agreement"]}
    assert t["B", "C"]["agree"] == t["B", "C"]["places"] == 1 and t["A", "B"]["agree"] == 0      # spelling is left out


def test_long_texts_are_collated_in_reasonable_time():
    import time
    text = invented(random.Random(3), 4000)
    a = [w for _ in range(15) for w in text()][:25000]
    rng = random.Random(3)
    b = [w if rng.random() > 0.08 else w + "ს" for w in a]
    t = time.time()
    r = collate.collate({"A": a, "B": b})
    assert time.time() - t < 25 and 1500 < len(r["entries"]) < 2500


def test_one_text_cannot_be_compared():
    with pytest.raises(ValueError):
        collate.collate({"A": A})


def test_a_text_that_repeats_a_chapter_is_still_aligned():
    text = invented(random.Random(6), 3000)()[:3000]
    r = collate.collate({"A": text[:2000] + text[500:3000], "B": text[1000:1900]})
    assert r["entries"] == [] and len(r["gaps"]) == 0 and r["coverage"]["B"][1] - r["coverage"]["B"][0] == 900
