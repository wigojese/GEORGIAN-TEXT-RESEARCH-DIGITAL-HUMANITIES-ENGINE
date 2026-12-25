import random

import pytest

from gtrdh.runs import Refused
from gtrdh.themes import lists, topics

SHEET = {"name": "t", "guideline": "g", "entries": [
    {"name": "სიკვდილი", "kind": "theme", "words": ["სიკვდილ*", "სიყვარული"], "not": ["სიკვდილიანი"]},
    {"name": "წუთისოფელი", "kind": "motif", "words": ["წუთი* სოფ*", "წუთისოფ*"]}]}


def test_words_beginnings_and_phrases_are_found_in_old_spelling_too():
    words = "სიკვდილისა სიყუარული სიკვდილიანი წუთისა სოფლისა წუთისოფელი ხე".split()
    r = lists.occurrences(words, lists.check(SHEET))
    assert [(x["entry"], x["first"], x["last"]) for x in r] == [("სიკვდილი", 0, 0), ("სიკვდილი", 1, 1), ("წუთისოფელი", 3, 4), ("წუთისოფელი", 5, 5)]


@pytest.mark.parametrize("change, message", [({"guideline": ""}, "guideline"), ({"entries": []}, "entries"), ({"entries": [{"name": "ა", "kind": "theme", "words": ["*"]}]}, "too short"),
                                             ({"entries": [{"name": "ა", "kind": "mood", "words": ["აბგ"]}]}, "motif or place"),
                                             ({"entries": [{"name": "ა", "kind": "theme", "words": ["აბგ"], "at": [44.7, 41.8]}]}, "longitude"), ({"entries": [{"name": "ა", "kind": "place", "words": ["აბგ"], "at": [44.7, 41.8]}]}, "uncertain"), ({"entries": [{"name": "ა", "kind": "theme", "words": ["აბგ"]}] * 2}, "twice")])
def test_a_list_says_what_it_means(change, message):
    with pytest.raises(Refused, match=message):
        lists.check({**SHEET, **change})


def corpus(own=False):
    """Three subjects with twelve words each. With own=True every subject belongs to one author."""
    rng = random.Random(2)
    glue = [f"გ{a}{b}" for a in "აბგდ" for b in "ევზთ"]
    subject = [[f"{s}{a}{b}ო" for a in "აეი" for b in "ბგდვ"] for s in "ქღყ"]
    texts, labels = [], []
    for i in range(12):
        mix = [i % 3] * 6 if own else [0, 1, 2] * 2
        words = []
        for k in mix:
            words += [rng.choice(subject[k]) if rng.random() < 0.5 else rng.choice(glue) for _ in range(100)]
        texts.append(words)
        labels.append("ABC"[i % 3])
    return texts, labels, subject


@pytest.mark.parametrize("model", ["nmf", "lda"])
def test_planted_subjects_come_back(model):
    texts, labels, subject = corpus()
    r = topics.fit(texts, labels, model=model, topics=3, chunk=100, min_texts=2, frequent=10, resamples=3, seed=1)
    tops = [{w["word"] for w in t["words"][:8]} for t in r["topics"]]
    assert sorted(max(range(3), key=lambda k: len(t & set(subject[k]))) for t in tops) == [0, 1, 2]
    assert all(t["coherence"] > r["chance_coherence"] and t["stability"] > 0.6 for t in r["topics"])
    assert all(not t["one_author"] for t in r["topics"])


def test_a_topic_that_is_only_one_author_is_marked():
    texts, labels, _ = corpus(own=True)
    r = topics.fit(texts, labels, model="nmf", topics=3, chunk=100, min_texts=1, frequent=10, resamples=2, seed=1)
    assert all(t["one_author"] in "ABC" and t["largest_author_share"] > 0.8 for t in r["topics"])


def test_words_of_too_few_texts_are_left_out():
    texts, labels, _ = corpus()
    texts[0] = ["თამარიო"] * 40 + texts[0]
    r = topics.fit(texts, labels, model="nmf", topics=3, chunk=100, min_texts=2, frequent=10, resamples=2, seed=1)
    assert not any("თამარიო" == w["word"] for t in r["topics"] for w in t["words"])


def test_likeness_finds_the_parts_that_share_a_subject():
    texts, _, _ = corpus()
    r = topics.likeness(texts[:4], chunk=100, frequent=10, top=5, seed=1)
    assert all(p["a_chunk"] % 3 == p["b_chunk"] % 3 and p["a"] != p["b"] for p in r["pairs"])
    assert r["pairs"][0]["likeness"] > r["usual"]
