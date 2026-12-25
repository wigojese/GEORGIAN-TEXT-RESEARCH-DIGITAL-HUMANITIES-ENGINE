import random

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
    assert cal["same_author_right"] >= 0.8 and cal["lower"] <= cal["upper"]
    known = st.impostors(counts[1:], labels[1:], counts[0], n=20, metric="delta", iterations=60, seed=1)
    assert max(known, key=known.get) == "X" and st.verdict(known, cal) == ("consistent", ["X"])
    s = st.impostors(counts, labels, stranger, n=20, metric="delta", iterations=60, seed=1)
    assert st.verdict(s, cal)[0] in ("inconsistent", "undecided")


def test_the_same_seed_gives_the_same_scores(corpus):
    counts, labels = corpus
    a, b = (st.impostors(counts[1:], labels[1:], counts[0], n=20, metric="delta", iterations=30, seed=7) for _ in range(2))
    assert a == b


def test_verdict_names():
    cal = {"lower": 0.3, "upper": 0.7}
    assert st.verdict({"A": 0.9, "B": 0.1}, cal) == ("consistent", ["A"])
    assert st.verdict({"A": 0.2, "B": 0.1}, cal) == ("inconsistent", [])
    assert st.verdict({"A": 0.5, "B": 0.1}, cal) == ("undecided", ["A"])
    assert st.verdict({"A": 0.9, "B": 0.8}, cal) == ("undecided", ["A", "B"])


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
