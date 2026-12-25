import json
import random

from gtrdh.themes import reuse

LETTERS = "აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ"


def invented(rng, n, size=3000):
    words = [w for w in {"".join(rng.choices(LETTERS, k=rng.randint(3, 9))) for _ in range(size)}]
    words.sort()
    return lambda k=n: rng.choices(words, weights=[1 / (i + 1) for i in range(len(words))], k=k)


QUOTE = "მოყვარეთაგან სიყვარულისა ცეცხლი უშრეტელი დაუშრეტელად ეგზებოდა გულსა მეფისასა მარადის".split()


def planted(change=lambda q: q):
    rng = random.Random(4)
    text = invented(rng, 4000)
    a, b, c = text(), text(), text()
    return [a[:1000] + QUOTE + a[1000:], b[:3000] + change(list(QUOTE)) + b[3000:], c]


def test_a_planted_quotation_is_found_at_its_place_and_nothing_else():
    r = reuse.find(planted(), seed=1)
    assert len(r["pairs"]) == 1
    p = r["pairs"][0]
    assert (p["a"], p["b"]) == (0, 1) and p["a_span"] == (1000, 1009) and p["b_span"] == (3000, 3009)
    assert p["class"] == "exact_quotation" and p["score"] > r["limit"] and r["by_chance"] == 0


def test_old_spelling_other_endings_and_a_dropped_word_stay_near():
    def change(q):
        q[1] = "სიყუარულითა"
        del q[4]
        return q
    p, = reuse.find(planted(change), seed=1)["pairs"]
    assert p["class"] == "near_quotation" and p["shared"] == 8 and 0 < p["same_spelling"] < 1


def test_wording_that_many_texts_have_is_a_shared_expression():
    rng = random.Random(5)
    text = invented(rng, 1500)
    r = reuse.find([text()[:700] + QUOTE[:7] + text()[:700] for _ in range(5)], seed=1)
    assert r["pairs"] and all(p["class"] == "shared_expression" and p["texts_with_it"] == 5 for p in r["pairs"])


def test_the_same_vocabulary_without_the_same_order_is_no_reuse():
    rng = random.Random(6)
    text = invented(rng, 5000, size=300)
    assert reuse.find([text(), text()], seed=2)["pairs"] == []


def test_the_same_input_gives_the_same_result():
    assert reuse.find(planted(), seed=3) == reuse.find(planted(), seed=3)


def test_one_extreme_chance_hit_does_not_change_the_limit():
    rng = random.Random(7)
    text = invented(rng, 1500)
    texts = [text()[:700] + QUOTE[:8] + text()[:700] for _ in range(6)]
    assert len({reuse.find(texts, seed=s)["limit"] for s in range(4)}) == 1


def test_the_result_can_be_kept_as_json():
    rng = random.Random(3)
    text = invented(rng, 1500)
    r = reuse.find([text()[:700] + QUOTE + text()[:700] for _ in range(3)])
    json.dumps({"limit": r["limit"], "by_chance": r["by_chance"]})


def test_one_word_said_many_times_is_not_a_shared_passage():
    # Found in the validation of Phase 13: "ha, ha, ha" with another rare word counted as a long shared passage.
    rng = random.Random(4)
    text = invented(rng, 4000)
    a, b = text(), text()
    laugh = ["ხახა"] * 2 + ["გადიხარხარა"] + ["ხახა"] * 2
    r = reuse.find([a[:1000] + laugh + a[1000:], b[:3000] + laugh + b[3000:], text()], seed=1)
    assert not r["pairs"]
