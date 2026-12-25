import math

import pytest

from gtrdh.analysis import lexical as lx
from gtrdh.analysis import stats


def test_dispersion_matches_hand_computed_values():
    even = lx.dispersion([2, 2], [100, 100])
    assert even == {"range": 2, "parts": 2, "dp": 0.0, "dp_norm": 0.0}
    one = lx.dispersion([4, 0], [100, 100])
    assert one["dp"] == 0.5 and one["dp_norm"] == 1.0 and one["range"] == 1
    # parts of 10, 30, 60 percent; counts 1, 3, 0 of 4: |.25-.1| + |.75-.3| + |0-.6| = 1.2, half is .6, divided by 1-.1
    d = lx.dispersion([1, 3, 0], [10, 30, 60])
    assert d["dp"] == pytest.approx(0.6) and d["dp_norm"] == pytest.approx(0.6 / 0.9)


def test_dispersion_says_nothing_about_a_single_part():
    assert lx.dispersion([3], [10])["dp"] is None


def test_diversity():
    d = lx.diversity("ა ბ ა გ".split(), window=2)
    assert (d["words"], d["types"], d["hapax"], d["ttr"]) == (4, 3, 2, 0.75)
    assert d["mattr"] == 1.0                                   # every window of two has two different words
    # Yule: 10^4 * (sum i^2 V_i - N) / N^2 = 10^4 * ((1*2 + 4*1) - 4) / 16
    assert d["yule_k"] == pytest.approx(1250)


def test_moving_average_is_missing_when_the_text_is_shorter_than_the_window():
    assert lx.diversity(["ა", "ბ"], window=10)["mattr"] is None


def test_moving_average_equals_the_plain_definition():
    import random
    rng = random.Random(1)
    w = rng.choices("აბგდევზ", k=300)
    plain = sum(len(set(w[i:i + 50])) / 50 for i in range(len(w) - 49)) / (len(w) - 49)
    assert lx.diversity(w, window=50)["mattr"] == pytest.approx(plain)


def test_ngrams_do_not_cross_sentences_and_maximal_phrases_win():
    s = ["ა ბ გ".split(), "ა ბ გ".split(), "ბ გ დ".split()]
    assert lx.ngrams(s, 2)[("ა", "ბ")] == 2 and ("გ", "ა") not in lx.ngrams(s, 2)
    r = lx.repeated_phrases(s, 2, 4, 2)
    assert r == [{"phrase": "ბ გ", "words": 2, "count": 3}, {"phrase": "ა ბ გ", "words": 3, "count": 2}]


def test_collocates_with_known_numbers():
    s = ["ა ბ".split(), "ა ბ".split(), "ა გ".split(), "დ ე".split()]
    r = {c["word"]: c for c in lx.collocates(s, {"ა"}, span=1, min_count=1)}
    assert r["ბ"]["together"] == 2 and r["ბ"]["count"] == 2 and r["ბ"]["node_count"] == 3
    assert r["ბ"]["log_dice"] == pytest.approx(14 + math.log2(2 * 2 / (3 + 2)))
    # 3 places around the node in a text of 8 words, 3 of them the node: expected = places * f / (N - node)
    assert r["ბ"]["expected"] == pytest.approx(3 * 2 / 5) and r["ბ"]["mi"] == pytest.approx(math.log2(2 / 1.2))
    assert "დ" not in r


def test_log_likelihood_against_a_published_formula():
    # Rayson and Garside: E = N_i * sum(O) / sum(N); LL = 2 * sum(O ln(O/E))
    e1, e2 = 1000 * 30 / 3000, 2000 * 30 / 3000
    assert lx.log_likelihood(20, 1000, 10, 2000) == pytest.approx(2 * (20 * math.log(20 / e1) + 10 * math.log(10 / e2)))
    assert lx.log_likelihood(0, 10, 0, 10) == 0


def test_tf_idf_gives_nothing_to_words_that_are_everywhere():
    r = lx.tf_idf([["ა", "ბ", "ბ"], ["ა", "გ"]])
    assert r[0]["ა"] == 0 and r[0]["ბ"] == pytest.approx(2 / 3 * math.log(2)) and "ბ" not in r[1]


def test_zeta():
    t = [["ა"] * 5 + ["ბ"] * 5]
    c = [["გ"] * 10]
    z = lx.zeta(t, c, segment=5)
    assert z["ა"] == 0.5 and z["გ"] == -1.0


def test_key_words_are_tested_on_texts_not_on_pooled_words():
    loud = [["ხმა"] * 500 + ["სხვა"] * 500] + [["სხვა"] * 1000 for _ in range(5)]
    quiet = [["სხვა"] * 1000 for _ in range(6)]
    k = {r["word"]: r for r in lx.keywords(loud, quiet, segment=500, min_texts=1, permutations=999, seed=1)["words"]}
    assert k["ხმა"]["log_likelihood"] > 100                     # pooled words look overwhelming
    assert k["ხმა"]["p"] == pytest.approx(1.0)                  # but only one text has the word


def test_key_words_find_a_real_difference():
    import random
    rng = random.Random(3)
    a = [rng.choices(["ხმა", "სხვა", "კაცი"], [3, 5, 5], k=1000) for _ in range(10)]
    b = [rng.choices(["ხმა", "სხვა", "კაცი"], [1, 5, 5], k=1000) for _ in range(10)]
    r = lx.keywords(a, b, segment=200, permutations=2000, seed=1)
    top = next(x for x in r["words"] if x["word"] == "ხმა")
    assert top["p_adjusted"] < 0.01 and top["difference"] > 0 and top["low"] > 0 and not r["warnings"]


def test_small_groups_are_described_and_not_tested():
    r = lx.keywords([["ა"] * 50], [["ბ"] * 50, ["ა", "ბ"] * 25], segment=10, seed=1)
    assert r["words"][0]["p"] is None and any("not tested" in w for w in r["warnings"])


def test_exact_permutation_when_there_are_few_arrangements():
    # 3 against 3 fully separated: 2 of 20 arrangements are as extreme
    assert stats.permutation_many([[1.0], [1.0], [1.0]], [[0.0], [0.0], [0.0]], seed=1) == ([pytest.approx(0.1)], [pytest.approx(0.1)])


def test_many_words_do_not_hide_a_real_difference():
    # Found in the validation of Phase 13: p was multiplied by the number of words, and its smallest value is one in the number of shuffles.
    # With 2,000 words and 9,999 shuffles nothing could ever fall under 0.05.
    import random
    rng, noise = random.Random(3), [f"სიტყვა{i}" for i in range(400)]
    a = [rng.choices(noise, k=2000) + ["ხმა"] * 60 for _ in range(10)]
    b = [rng.choices(noise, k=2000) + ["ხმა"] * 15 for _ in range(10)]
    r = lx.keywords(a, b, segment=500, permutations=999, seed=1)
    found = [w["word"] for w in r["words"] if w["p_adjusted"] < 0.05]
    assert r["tested"] == 401 and found == ["ხმა"]


def test_adjusted_p_compares_with_the_largest_difference_of_every_shuffle():
    # Two columns, 3 against 3, all 20 arrangements. The first separates the groups fully: 2 of 20 arrangements reach it.
    # The second is the first in another order of texts. Its own p is larger, and a shuffle that separates the first column counts against it too.
    a, b = [[1.0, 1.0], [1.0, 1.0], [1.0, 0.0]], [[0.0, 1.0], [0.0, 0.0], [0.0, 0.0]]
    p, adjusted = stats.permutation_many(a, b, seed=1)
    assert p[0] == pytest.approx(0.1)
    assert adjusted[0] == pytest.approx(0.2)                   # 2 arrangements separate the first column, 2 others the second
    assert all(x >= y for x, y in zip(adjusted, p))


def test_bootstrap_interval_is_repeatable_and_contains_the_mean():
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    a = stats.bootstrap_difference(x, [0.0] * 5, seed=5)
    assert a == stats.bootstrap_difference(x, [0.0] * 5, seed=5) and a[0] < 3 < a[1]


def test_interval_of_a_share():
    # Wilson's score interval, worked out by hand: z = 1.96; for 5 of 10 the half width is z*sqrt(.25/10 + z*z/400)/(1+z*z/10)
    assert stats.wilson(5, 10) == pytest.approx((0.2366, 0.7634), abs=1e-4)
    low, high = stats.wilson(0, 20)
    assert low == 0.0 and high == pytest.approx(0.1611, abs=1e-4)      # none in twenty trials does not mean never
    assert stats.wilson(0, 0) == (None, None)


def test_a_repeat_may_differ_by_rounding_but_not_by_more():
    # Validation of Phase 13: with another number of computing threads topics moved by 1.6e-15, and the program called the run "different".
    from gtrdh.study import alike
    a = {"rows": [["სიტყვა", 0.25, 3, None]]}
    assert alike(a, {"rows": [["სიტყვა", 0.25 + 2e-15, 3, None]]})
    for other in (["სიტყვა", 0.25001, 3, None], ["სიტყვა", 0.25, 4, None], ["სხვა", 0.25, 3, None], ["სიტყვა", 0.25, 3, 0.0], ["სიტყვა", 0.25, 3]):
        assert not alike(a, {"rows": [other]})
    assert not alike({"p": 1.0}, {"q": 1.0}) and not alike(1, True)
