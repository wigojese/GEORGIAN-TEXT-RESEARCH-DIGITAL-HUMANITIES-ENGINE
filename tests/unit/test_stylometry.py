import random
from collections import Counter

import numpy as np
import pytest

from gtrdh.analysis import stylometry as st

X = np.array([[4.0, 2.0, 1.0], [2.0, 2.0, 3.0], [0.0, 5.0, 2.0]])


def test_features():
    w = ["ა", "ბ", "ა", "გ"]
    assert st.features(w, "words")["ა"] == 2
    assert st.features(w, "words", 2)[("ა ბ")] == 1
    assert st.features(["აბ", "გ"], "characters", 2) == {"აბ": 1, "ბ ": 1, " გ": 1}
    with pytest.raises(ValueError):
        st.features(w, "letters")


def test_table_takes_the_most_frequent_features_as_percentages():
    t = st.Table.build([{"ა": 3, "ბ": 1}, {"ა": 1, "გ": 1}], 2)
    assert t.features == ["ა", "ბ"] and t.values.tolist() == [[75.0, 25.0], [50.0, 0.0]]


def test_culling_drops_features_found_in_too_few_texts():
    assert st.Table.build([{"ა": 3, "ბ": 9}, {"ა": 1}], 10, culling=1.0).features == ["ა"]


def test_burrows_delta_by_hand():
    mean, sd = X.mean(0), X.std(0, ddof=1)
    z = (X - mean) / sd
    d = st.distances(X, "delta")
    assert d[0, 1] == pytest.approx(np.abs(z[0] - z[1]).sum() / 3) and d[0, 0] == 0 and (d == d.T).all()


def test_other_distances_by_hand():
    z = (X - X.mean(0)) / X.std(0, ddof=1)
    assert st.distances(X, "cosine-delta")[0, 2] == pytest.approx(1 - z[0] @ z[2] / np.linalg.norm(z[0]) / np.linalg.norm(z[2]))
    assert st.distances(X, "manhattan")[0, 1] == 4
    assert st.distances(X, "eder")[0, 1] == pytest.approx((np.abs(z[0] - z[1]) * [4 / 3, 3 / 3, 2 / 3]).sum())
    assert st.distances(X, "quadratic-delta")[0, 1] == pytest.approx(np.sqrt(((z[0] - z[1]) ** 2).sum()) / 3)


def test_a_feature_that_never_varies_does_not_break_the_scaling():
    assert np.isfinite(st.distances(np.array([[1.0, 2.0], [1.0, 3.0], [1.0, 5.0]]), "delta")).all()


def author(rng, weights, n=3000):
    return rng.choices("abcdefghijklmnopqrst", weights, k=n)


@pytest.fixture(scope="module")
def corpus():
    """Three invented authors with their own word habits, six texts each."""
    rng = random.Random(4)
    words, labels = [], []
    for a in "XYZ":
        habit = [rng.uniform(1, 4) for _ in range(20)]
        for _ in range(6):
            words.append(author(rng, habit))
            labels.append(a)
    return [st.features(w, "words") for w in words], labels


def test_leave_one_out_finds_known_authors_and_beats_chance(corpus):
    counts, labels = corpus
    r = st.leave_one_out(counts, labels, n=20, metric="delta", permutations=200, seed=1)
    assert r["correct"] == r["texts"] == 18 and r["majority_share"] == pytest.approx(1 / 3) and r["p"] < 0.01
    assert r["by_author"]["X"] == {"texts": 6, "correct": 6}


def test_texts_of_the_same_work_do_not_help_each_other(corpus):
    counts, labels = corpus
    works = [f"{l}{i // 2}" for i, l in enumerate(labels)]
    r = st.leave_one_out(counts, labels, n=20, metric="delta", groups=works, permutations=0, seed=1)
    for row, w in zip(r["rows"], works):
        assert works[row["nearest_text"]] != w


def test_random_labels_do_not_beat_chance(corpus):
    counts, labels = corpus
    mixed = labels[:]
    random.Random(9).shuffle(mixed)
    assert st.leave_one_out(counts, mixed, n=20, metric="delta", permutations=200, seed=1)["p"] > 0.05


def test_a_single_text_of_an_author_cannot_be_tested(corpus):
    counts, labels = corpus
    r = st.leave_one_out(counts + [counts[0]], labels + ["alone"], n=20, metric="delta", permutations=0, seed=1)
    assert r["texts"] == 18 and r["not_tested"] == ["alone"]


def test_impostors_recognise_the_author_and_reject_a_stranger(corpus):
    counts, labels = corpus
    rng = random.Random(50)
    stranger = st.features(author(rng, [rng.uniform(1, 4) for _ in range(20)]), "words")
    cal = st.calibrate(counts, labels, n=20, metric="delta", iterations=60, seed=1)
    assert cal["known_named_right"] >= 0.7 and cal["strangers_named"] <= 0.1
    known = st.compare(counts[1:], labels[1:], counts[0], n=20, metric="delta", iterations=60, seed=1)
    assert max(known, key=lambda a: known[a]["share"]) == "X" and st.verdict(known, cal) == ("consistent", ["X"])
    s = st.compare(counts, labels, stranger, n=20, metric="delta", iterations=60, seed=1)
    assert st.verdict(s, cal)[0] in ("inconsistent", "undecided")


def test_limits_hold_back_when_strangers_look_alike():
    # The true author always wins every round, but so does somebody else when the author is missing, and at the same distance.
    case = lambda right, d: {"author": right, "present": {"A": {"share": float(right == "A"), "distance": d}, "B": {"share": float(right == "B"), "distance": d}, "C": {"share": 0.0, "distance": 2.0}},
                             "absent": {("B" if right == "A" else "A"): {"share": 1.0, "distance": d}, "C": {"share": 0.0, "distance": 2.0}}}
    cases = [case("A", 0.5), case("B", 0.5)] * 10
    limits = st.limits_from(cases)
    assert st.verdict(cases[0]["present"], limits)[0] != "consistent"
    for c in cases:                                    # now strangers stand farther away than the true author
        for v in c["absent"].values():
            v["distance"] += 0.4
    limits = st.limits_from(cases)
    assert st.verdict(cases[0]["present"], limits) == ("consistent", ["A"]) and st.verdict(cases[0]["absent"], limits)[0] == "inconsistent"


def test_the_same_seed_gives_the_same_scores(corpus):
    counts, labels = corpus
    a, b = (st.compare(counts[1:], labels[1:], counts[0], n=20, metric="delta", iterations=30, seed=7) for _ in range(2))
    assert a == b


def test_verdict_names():
    cal, v = {"share": 0.7, "near": 1.0, "far": 1.3}, lambda **k: st.verdict({a: {"share": s, "distance": d} for a, (s, d) in k.items()}, cal)
    assert v(A=(0.9, 0.8), B=(0.1, 1.2)) == ("consistent", ["A"])
    assert v(A=(0.9, 1.1), B=(0.1, 1.2)) == ("undecided", ["A", "B"])
    assert v(A=(1.0, 1.5), B=(0.1, 1.6)) == ("inconsistent", [])
    assert v(A=(0.9, 0.8), B=(0.8, 0.9)) == ("undecided", ["A", "B"])


def test_clusters_and_tree(corpus):
    counts, labels = corpus
    d = st.distances(st.Table.build(counts, 20).values, "delta")
    link = st.cluster(d)
    names = [f"{l}{i}" for i, l in enumerate(labels)]
    groups = st.cut(link, 3)
    assert len({(l, g) for l, g in zip(labels, groups)}) == 3
    tree = st.newick(link, names)
    assert tree.endswith(";") and all(tree.count(n + ":") == 1 for n in names)


def test_consensus_reports_only_groups_that_return(corpus):
    counts, labels = corpus
    c = st.consensus(counts, [10, 14, 20], metric="delta", share=0.6)
    groups = {frozenset(g["texts"]): g["share"] for g in c}
    for a in range(3):
        assert groups[frozenset(range(a * 6, a * 6 + 6))] == 1.0
    assert all(0.6 <= s <= 1 for s in groups.values())


def test_principal_components():
    p = st.principal_components(X)
    assert sum(p["explained"]) == pytest.approx(1.0) and len(p["scores"]) == 3 and len(p["loadings"][0]) == 3


def test_rolling_windows_see_where_the_hand_changes(corpus):
    counts, labels = corpus
    rng = random.Random(4)
    habits = [[rng.uniform(1, 4) for _ in range(20)]]
    [author(rng, habits[0]) for _ in range(6)]
    habits.append([rng.uniform(1, 4) for _ in range(20)])
    text = author(rng, habits[0], 6000) + author(rng, habits[1], 6000)
    r = st.rolling(counts, labels, text, lambda w: st.features(w, "words"), n=20, metric="delta", window=2000, step=1000)
    assert r[0]["nearest"] == "X" and r[-1]["nearest"] == "Y" and r[0]["start_word"] == 0 and r[-1]["end_word"] == 12000


STYLO = {  # upper triangles from R 4.3.3 with stylo 0.7.71: dist.delta, dist.wurzburg, dist.eder, dist.argamon; stats::dist for manhattan
    "delta": [1.085244881685, 0.959264387467, 1.156756911287, 1.765457512513, 1.101502397145, 1.026503715413, 1.655043214223, 0.885569375839, 1.032947000036, 0.926587001403],
    "cosine-delta": [1.014529234446, 0.931094676963, 1.365925442475, 1.72236197001, 1.441553785881, 1.280880665063, 1.436780608738, 1.274921494302, 1.095378429714, 0.846420365769],
    "eder": [7.042290626816, 5.257182295886, 6.36040829118, 9.79354496114, 5.856483543716, 4.8206918361, 8.590686167461, 4.612991130438, 6.280799472891, 5.122942462737],
    "quadratic-delta": [0.49641235305, 0.408576242698, 0.488205581166, 0.695293738584, 0.484518245195, 0.459707060742, 0.621970594725, 0.362190964784, 0.471296609687, 0.422638658486],
    "manhattan": [11.82, 10.47, 13.18, 21.43, 11.79, 11.68, 19.41, 10.47, 12.52, 11.85],
}


@pytest.mark.parametrize("metric", list(STYLO))
def test_distances_agree_with_the_r_package_stylo(metric):
    x = np.array([[5.93, 2.27, 1.15, 0.18, 0.78, 1.98, 1.33, 0.64], [2.37, 3.23, 1.7, 2.47, 1.44, 5.62, 1.37, 0.76], [3.09, 1.79, 0.71, 2.05, 1.16, 1.7, 4.22, 1.93], [1.42, 2.54, 1.4, 1.98, 2.73, 0.32, 0.71, 2.76], [0.14, 2.13, 4.68, 2.17, 4.22, 1.23, 4.92, 2.84]])
    assert st.distances(x, metric)[np.triu_indices(5, 1)] == pytest.approx(STYLO[metric], abs=1e-9)


def test_a_feature_list_for_some_texts_ignores_the_others():
    counts = [Counter("აააბ"), Counter("ბბგ"), Counter("დდდდდდ")]
    pool = st.Pool(counts)
    chosen = pool.choose([0, 1], 3)
    t = st.Table.build(counts[:2], 3)
    assert [pool.names[i] for i in chosen] == t.features == ["ა", "ბ", "გ"] and np.allclose(pool.values([0, 1], chosen), t.values)
    assert np.allclose(pool.values([2], chosen), 0)
