"""Distances between texts, groups of texts, and tests on texts of known authors.

A distance says how alike two texts are under the chosen features. It is not a probability and does not name an author.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.cluster import hierarchy
from scipy.spatial.distance import squareform

METRICS = {"delta": "Burrows's Delta", "cosine-delta": "Cosine Delta (Würzburg)", "eder": "Eder's Delta", "quadratic-delta": "Argamon's quadratic Delta", "manhattan": "Manhattan distance on relative frequencies"}


def features(words, kind: str, n: int = 1) -> Counter:
    """words: word sequences of length n. characters: letter sequences of length n over words joined by one space."""
    if kind == "words":
        return Counter(words) if n == 1 else Counter(" ".join(words[i:i + n]) for i in range(len(words) - n + 1))
    if kind == "characters":
        s = " ".join(words)
        return Counter(s[i:i + n] for i in range(len(s) - n + 1))
    raise ValueError(f"Unknown feature kind '{kind}'. Use words or characters")


@dataclass
class Table:
    features: list[str]
    values: np.ndarray                 # texts x features, percent of all features of the text

    @classmethod
    def build(cls, counts, n: int, *, culling: float = 0.0, only=None) -> "Table":
        """The n most frequent features of these texts. culling: least share of texts that must have a feature. only: a given word list."""
        total, df = Counter(), Counter()
        for c in counts:
            total.update(c)
            df.update(c.keys())
        names = sorted((f for f in total if df[f] >= culling * len(counts) and (only is None or f in only)), key=lambda f: (-total[f], f))[:n]
        return cls(names, rows(counts, names))


def rows(counts, names) -> np.ndarray:
    return np.array([[100 * c.get(f, 0) / max(sum(c.values()), 1) for f in names] for c in counts], float).reshape(len(counts), len(names))


@dataclass
class Scale:
    """Means, spreads and weights learned from the comparison texts only."""
    metric: str
    mean: np.ndarray
    sd: np.ndarray
    weight: np.ndarray

    @classmethod
    def fit(cls, x, metric):
        if metric not in METRICS:
            raise ValueError(f"Unknown distance '{metric}'. Use one of: {', '.join(METRICS)}")
        k = x.shape[1]
        sd = x.std(0, ddof=1) if len(x) > 1 else np.zeros(k)
        varies = sd > 1e-12
        weight = varies.astype(float)
        if metric == "eder":                           # weights of the R package stylo, version 0.7.71: (n+1)/n for the first feature down to 2/n
            weight = weight * (np.arange(k, 0, -1) + 1) / k
        if metric == "manhattan":
            return cls(metric, np.zeros(k), np.ones(k), np.ones(k))
        return cls(metric, x.mean(0), np.where(varies, sd, 1.0), weight)

    def apply(self, x):
        return (x - self.mean) / self.sd * self.weight


def between(a, b, metric) -> np.ndarray:
    """Distances of scaled rows a to scaled rows b."""
    if metric == "cosine-delta":
        na, nb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
        return 1 - (a @ b.T) / np.maximum(np.outer(na, nb), 1e-300)
    diff = a[:, None, :] - b[None, :, :]
    if metric == "quadratic-delta":
        return np.sqrt((diff ** 2).sum(2)) / a.shape[1]
    d = np.abs(diff).sum(2)
    return d / a.shape[1] if metric == "delta" else d


def distances(x, metric: str) -> np.ndarray:
    z = Scale.fit(np.asarray(x, float), metric).apply(np.asarray(x, float))
    d = np.vstack([between(z[i:i + 1], z, metric) for i in range(len(z))])
    np.fill_diagonal(d, 0.0)
    return (d + d.T) / 2


# ---------- groups ----------

def cluster(d, method="average"):
    return hierarchy.linkage(squareform(d, checks=False), method=method)


def cut(link, groups: int) -> list[int]:
    return hierarchy.fcluster(link, groups, criterion="maxclust").tolist()


def newick(link, names) -> str:
    """The tree in the Newick format, which tree viewers read."""
    clean = [str(n).translate(str.maketrans({c: "_" for c in " (),:;[]'"})) for n in names]
    node = {i: (n, 0.0) for i, n in enumerate(clean)}
    for i, (a, b, h, _) in enumerate(link):
        (ta, ha), (tb, hb) = node[int(a)], node[int(b)]
        node[len(clean) + i] = (f"({ta}:{max(h - ha, 0):.5f},{tb}:{max(h - hb, 0):.5f})", h)
    return node[len(clean) + len(link) - 1][0] + ";" if len(link) else clean[0] + ";"


def _groups_of(link, n):
    members = {i: frozenset([i]) for i in range(n)}
    for i, (a, b, *_) in enumerate(link):
        members[n + i] = members[int(a)] | members[int(b)]
        if len(members[n + i]) < n:
            yield members[n + i]


def consensus(counts, sizes, *, metric="delta", share=0.5, method="average", culling=0.0) -> list[dict]:
    """Groups that come back when the length of the feature list changes. It shows stability of the picture, not that it is right."""
    seen = Counter()
    for n in sizes:
        seen.update(set(_groups_of(cluster(distances(Table.build(counts, n, culling=culling).values, metric), method), len(counts))))
    return [{"texts": sorted(g), "share": c / len(sizes)} for g, c in sorted(seen.items(), key=lambda x: (-x[1], -len(x[0]), sorted(x[0]))) if c / len(sizes) >= share]


def principal_components(x, components=2) -> dict:
    s = Scale.fit(np.asarray(x, float), "delta")
    z = s.apply(np.asarray(x, float))
    u, sv, vt = np.linalg.svd(z, full_matrices=False)
    for i in range(len(vt)):                           # fix the sign, so that a repeat gives the same picture
        if vt[i][np.abs(vt[i]).argmax()] < 0:
            vt[i], u[:, i] = -vt[i], -u[:, i]
    power = sv ** 2
    return {"explained": (power / power.sum()).tolist(), "scores": (u * sv)[:, :components].tolist(), "loadings": vt[:components].tolist()}


# ---------- known authors ----------

def _nearest(counts, train, test, n, metric, culling, only):
    """Features, means and spreads come from the training texts alone."""
    t = Table.build([counts[i] for i in train], n, culling=culling, only=only)
    s = Scale.fit(t.values, metric)
    return between(s.apply(rows([test], t.features)), s.apply(t.values), metric)[0]


def leave_one_out(counts, labels, *, n, metric, groups=None, culling=0.0, only=None, permutations=999, seed=0) -> dict:
    """Each text is given to the author of its nearest other text. Texts of the same group (one work) are left out together."""
    groups = list(range(len(counts))) if groups is None else groups
    order, testable, alone = [], [], set()
    for i in range(len(counts)):
        train = [j for j in range(len(counts)) if groups[j] != groups[i]]
        if labels[i] not in {labels[j] for j in train}:
            alone.add(labels[i])
            continue
        d = _nearest(counts, train, counts[i], n, metric, culling, only)
        k = int(np.argmin(d))
        other = [x for x, j in zip(d, train) if labels[j] != labels[train[k]]]
        testable.append(i)
        order.append({"text": i, "author": labels[i], "nearest_text": train[k], "nearest_author": labels[train[k]], "distance": float(d[k]), "next_author_distance": float(min(other)) if other else None})
    right = sum(r["author"] == r["nearest_author"] for r in order)
    by: dict = defaultdict(lambda: {"texts": 0, "correct": 0})
    for r in order:
        by[r["author"]]["texts"] += 1
        by[r["author"]]["correct"] += r["author"] == r["nearest_author"]
    out = {"texts": len(order), "correct": right, "accuracy": right / len(order) if order else None, "majority_share": max(Counter(labels[i] for i in testable).values()) / len(order) if order else None,
           "mean_by_author": float(np.mean([v["correct"] / v["texts"] for v in by.values()])) if by else None, "by_author": dict(by), "not_tested": sorted(alone), "rows": order, "p": None}
    if permutations and order:
        # The nearest text does not depend on the labels, so only the labels are shuffled. Texts of one work move together.
        rng, units = np.random.default_rng(seed), list(dict.fromkeys(groups))
        lab = {g: labels[groups.index(g)] for g in units}
        hits = 0
        for _ in range(permutations):
            new = dict(zip(units, rng.permutation([lab[g] for g in units])))
            hits += sum(new[groups[r["text"]]] == new[groups[r["nearest_text"]]] for r in order) >= right
        out["p"] = (hits + 1) / (permutations + 1)
    return out


def _impostor_scores(z_train, labels, z_test, metric, iterations, rng, share):
    """How often the nearest text belongs to the candidate, when half of the features and half of the other texts are drawn at random."""
    lab = np.array(labels)
    names = sorted(set(labels))
    k, m = z_train.shape[1], len(lab)
    score = dict.fromkeys(names, 0)
    for _ in range(iterations):
        f = rng.permutation(k)[:max(1, round(k * share))]
        d = between(z_test[:, f], z_train[:, f], metric)[0]
        lottery = rng.random(m)
        for c in names:
            own = lab == c
            others = np.flatnonzero(~own)
            drawn = others[np.argsort(lottery[others])[:max(1, round(len(others) * share))]]
            score[c] += d[own].min() < d[drawn].min()
    return {c: s / iterations for c, s in score.items()}


def impostors(counts, labels, test, *, n, metric, iterations=100, share=0.5, culling=0.0, only=None, seed=0) -> dict[str, float]:
    """The general impostors method. The scores are shares of rounds won, not probabilities of authorship."""
    if len(set(labels)) < 2:
        raise ValueError("At least two authors are needed: a candidate and somebody who did not write the text")
    t = Table.build(counts, n, culling=culling, only=only)
    s = Scale.fit(t.values, metric)
    return _impostor_scores(s.apply(t.values), labels, s.apply(rows([test], t.features)), metric, iterations, np.random.default_rng(seed), share)


def _c_at_1(same, different, lower, upper):
    """Share of right answers, where an unanswered case counts as much as the answered ones do on average (Peñas and Rodrigo's c@1)."""
    n = len(same) + len(different)
    right = sum(s >= upper for s in same) + sum(s <= lower for s in different)
    open_ = sum(lower < s < upper for s in same + different)
    return (right + right / n * open_) / n


def _thresholds(same, different):
    grid = [i / 20 for i in range(21)]
    # Each kind of case weighs the same, though there are many more wrong candidates than right ones.
    k = max(1, round(len(different) / max(len(same), 1)))
    return max(((_c_at_1(same * k, different, lo, hi), lo, hi) for lo in grid for hi in grid if lo < hi), key=lambda x: (x[0], x[2] - x[1], x[2]))


def calibrate(counts, labels, *, n, metric, groups=None, iterations=100, share=0.5, culling=0.0, only=None, seed=0) -> dict:
    """Find the limits below which a candidate is rejected and above which a text is called consistent, on texts of known authors.

    The error rates come from authors who took no part in setting the limits.
    """
    groups = list(range(len(counts))) if groups is None else groups
    cases = []                                         # (author, candidate, score)
    for i in range(len(counts)):
        train = [j for j in range(len(counts)) if groups[j] != groups[i]]
        lab = [labels[j] for j in train]
        if labels[i] not in lab or len(set(lab)) < 2:
            continue
        s = impostors([counts[j] for j in train], lab, counts[i], n=n, metric=metric, iterations=iterations, share=share, culling=culling, only=only, seed=seed + i)
        cases += [(labels[i], c, v) for c, v in s.items()]
    if not cases:
        raise ValueError("No author has two texts from different works, so nothing can be calibrated")
    split = lambda rows: ([v for a, c, v in rows if a == c], [v for a, c, v in rows if a != c])
    score, lower, upper = _thresholds(*split(cases))
    tally = Counter()
    for held in sorted({a for a, *_ in cases}):
        rest = [x for x in cases if x[0] != held]
        lo, hi = _thresholds(*split(rest))[1:] if split(rest)[0] else (lower, upper)
        for a, c, v in cases:
            if a == held:
                tally["same" if a == c else "different", "yes" if v >= hi else "no" if v <= lo else "open"] += 1
    same, diff = (sum(tally[k, x] for x in ("yes", "no", "open")) for k in ("same", "different"))
    return {"lower": lower, "upper": upper, "c_at_1": score, "same_author_cases": same, "different_author_cases": diff,
            "same_author_right": tally["same", "yes"] / same, "same_author_wrong": tally["same", "no"] / same, "different_author_right": tally["different", "no"] / diff, "different_author_wrong": tally["different", "yes"] / diff}


def verdict(scores, calibration) -> tuple[str, list[str]]:
    """consistent with one candidate, inconsistent with all, or undecided."""
    high = sorted((c for c, s in scores.items() if s >= calibration["upper"]), key=lambda c: (-scores[c], c))
    middle = sorted((c for c, s in scores.items() if calibration["lower"] < s < calibration["upper"]), key=lambda c: (-scores[c], c))
    if len(high) == 1:
        return "consistent", high
    if not high and not middle:
        return "inconsistent", []
    return "undecided", high or middle


def rolling(counts, labels, words, extract, *, n, metric, window=5000, step=1000, culling=0.0, only=None) -> list[dict]:
    """Nearest author for each window of a text. Neighbouring windows share words, so they are not independent evidence."""
    t = Table.build(counts, n, culling=culling, only=only)
    s = Scale.fit(t.values, metric)
    z, out = s.apply(t.values), []
    for a in range(0, max(len(words) - window, 0) + 1, step):
        d = between(s.apply(rows([extract(words[a:a + window])], t.features)), z, metric)[0]
        by = {l: float(min(x for x, y in zip(d, labels) if y == l)) for l in sorted(set(labels))}
        ranked = sorted(by, key=by.get)
        out.append({"start_word": a, "end_word": min(a + window, len(words)), "nearest": ranked[0], "margin": by[ranked[1]] - by[ranked[0]] if len(ranked) > 1 else None, "distances": by})
    return out
