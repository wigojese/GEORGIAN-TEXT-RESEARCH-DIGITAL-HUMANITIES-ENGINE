"""Passages that two texts share.

Two words count as the same if their first letters agree after old spellings are joined, so another ending does not hide a quotation.
A shared passage is a chain of such words in the same order in both texts. Each word adds its rarity, each skipped word costs.
The same search runs over the same texts with their words shuffled. The limit is set so that at most one passage in a hundred could come from such chance.
"""
import bisect
from collections import Counter, defaultdict

import numpy as np

from ..preprocessing import normalize, profiles

STEM, REACH, GAP, WINDOW, MOST_PLACES = 5, 4, 1.5, 25, 60
ERROR = 0.01                           # share of chance hits that is accepted
FORMULA = 4                            # texts with the same passage from which on it counts as common wording


def folder():
    known: dict[str, str] = {}
    p = profiles.BUILT_IN["old-search"]

    def fold(w):
        if w not in known:
            known[w] = normalize.apply(w, p).text
        return known[w]
    return fold


def _seeds(stems: np.ndarray, starts: np.ndarray, rare: np.ndarray, size: int):
    """Pairs of rarer words that stand close together in one text, found again elsewhere: (place, other place)."""
    keys, places, text = [], [], np.searchsorted(starts, np.arange(len(stems)), side="right")
    for d in range(1, REACH + 1):
        i = np.arange(len(stems) - d)
        ok = rare[stems[i]] & rare[stems[i + d]] & (text[i] == text[i + d]) & (stems[i] != stems[i + d])
        i = i[ok]
        keys.append(stems[i].astype(np.int64) * size + stems[i + d])
        places.append(i)
    keys, places = np.concatenate(keys), np.concatenate(places)
    order = np.lexsort((places, keys))
    keys, places = keys[order], places[order]
    edge = np.flatnonzero(np.r_[True, keys[1:] != keys[:-1], True]) if len(keys) else np.array([0])
    for a, b in zip(edge[:-1], edge[1:]):
        if 1 < b - a <= MOST_PLACES:
            group = places[a:b]
            t = text[group]
            if t[0] != t[-1]:
                for x in range(b - a):
                    for y in range(x + 1, b - a):
                        if t[x] != t[y]:
                            yield int(t[x]) - 1, int(t[y]) - 1, int(group[x]), int(group[y])


def _chain(points, weight):
    """The best chain of matching places: rarity of its words less the words skipped on the way."""
    best: list[tuple[float, int]] = []
    for k, (i, j) in enumerate(points):
        top, back = 0.0, -1
        for m in range(k - 1, -1, -1):
            a, b = points[m]
            if i - a > 12:
                break
            if a < i and b < j and j - b <= 12 and (s := best[m][0] - GAP * max(i - a - 1, j - b - 1)) > top:
                top, back = s, m
        best.append((top + weight[i], back))
    k = max(range(len(points)), key=lambda x: (best[x][0], -x))
    score, out = best[k][0], []
    while k >= 0:
        out.append(points[k])
        k = best[k][1]
    return score, out[::-1]


def _passages(stems, starts, weight, rare, size, shortest):
    near: dict[tuple, list] = defaultdict(list)
    for a, b, i, j in _seeds(stems, starts, rare, size):
        near[a, b].append((i, j))
    ends = np.r_[starts[1:], len(stems)]
    out = []
    for (a, b), hits in sorted(near.items()):
        hits.sort()
        groups: list[list] = []
        for i, j in hits:                              # a group is what lies close together in both texts
            for g in reversed(groups[-8:]):
                if i - g[-1][0] <= WINDOW and abs(j - g[-1][1]) <= WINDOW:
                    g.append((i, j))
                    break
            else:
                groups.append([(i, j)])
        done: list[tuple] = []
        for g in groups:
            if any(p <= g[0][0] < q and r <= g[0][1] < s for p, q, r, s in done):
                continue
            i0, i1 = max(int(starts[a]), g[0][0] - WINDOW), min(int(ends[a]), g[-1][0] + WINDOW)
            j0, j1 = max(int(starts[b]), min(j for _, j in g) - WINDOW), min(int(ends[b]), max(j for _, j in g) + WINDOW)
            where: dict[int, list] = defaultdict(list)
            for j in range(j0, j1):
                where[int(stems[j])].append(j)
            points = [(i, j) for i in range(i0, i1) for j in where.get(int(stems[i]), ())]
            score, chain = _chain(points, weight)
            if len({int(stems[i]) for i, _ in chain}) >= shortest:      # different words: "ha, ha, ha" is one
                span = (chain[0][0], chain[-1][0] + 1, min(j for _, j in chain), chain[-1][1] + 1)
                if not any(p < span[1] and span[0] < q and r < span[3] and span[2] < s for p, q, r, s in done):
                    done.append(span)
                    out.append((a, b, score, chain))
    return out


def find(texts: list[list[str]], *, shortest=4, frequent=150, seed=0) -> dict:
    """texts: word sequences. Places in the result are word numbers inside each text, end excluded."""
    fold = folder()
    folded = [[fold(w) for w in t] for t in texts]
    number: dict[str, int] = {}
    stems = np.array([number.setdefault(w[:STEM], len(number)) for t in folded for w in t], dtype=np.int64)
    starts = np.array([0, *np.cumsum([len(t) for t in texts])[:-1]], dtype=np.int64)
    if len(stems) < 2:
        return {"pairs": [], "by_chance": 0, "limit": 0.0, "found_before_filter": 0}
    count = np.bincount(stems, minlength=len(number))
    rare = np.ones(len(number), dtype=bool)
    # The most frequent words are glue. In a small vocabulary they are at most a tenth of it.
    rare[np.argsort(-count, kind="stable")[:min(frequent, len(number) // 10)]] = False
    weight = np.log(len(stems) / count[stems])
    found = _passages(stems, starts, weight, rare, len(number), shortest)
    rng, shuffled = np.random.default_rng(seed), stems.copy()
    for a, b in zip(starts, np.r_[starts[1:], len(stems)]):
        shuffled[a:b] = rng.permutation(shuffled[a:b])
    chance = sorted(s for _, _, s, _ in _passages(shuffled, starts, np.log(len(stems) / count[shuffled]), rare, len(number), shortest))
    # One extreme hit among the shuffled texts must not decide. The limit is the lowest score at which chance gives at most one passage in a hundred.
    limit = 2 * float(np.log(len(stems)))              # below this, chance alone gives such chains among so many pairs of places
    scores = sorted(x[2] for x in found)
    for s in chance:
        if s >= limit and len(chance) - bisect.bisect_left(chance, s) > ERROR * (len(scores) - bisect.bisect_left(scores, s)):
            limit = np.nextafter(s, np.inf)
    kept = [x for x in found if x[2] >= limit]
    flat = [w for t in folded for w in t]
    spans: dict[int, list] = defaultdict(list)
    for a, b, _, chain in kept:
        spans[a].append((chain[0][0], chain[-1][0] + 1, b))
        spans[b].append((chain[0][1], chain[-1][1] + 1, a))
    for s in spans.values():
        s.sort()

    def others(t, s, e):
        """Texts that share at least half of this passage."""
        row = spans[t]
        k = bisect.bisect_left(row, (e,))
        return {o for x, y, o in row[:k] if 2 * (min(e, y) - max(s, x)) >= e - s} | {t}
    pairs = []
    for a, b, score, chain in kept:
        s, e, x, y = chain[0][0], chain[-1][0] + 1, chain[0][1], chain[-1][1] + 1
        same, n, length = sum(flat[i] == flat[j] for i, j in chain), len(chain), max(e - s, y - x)
        many = len(others(a, s, e) | others(b, x, y))
        if n < 5 or (n < 10 and (many >= FORMULA or n < 0.6 * length)):
            kind = "shared_expression"
        else:
            kind = "exact_quotation" if n == e - s == y - x and same == n else "near_quotation" if n >= 0.6 * length else "paraphrase"
        oa, ob = int(starts[a]), int(starts[b])
        pairs.append({"a": a, "b": b, "a_span": (s - oa, e - oa), "b_span": (x - ob, y - ob), "shared": n, "score": float(score), "same_spelling": same / n, "texts_with_it": many, "class": kind,
                      "a_words": [i - oa for i, _ in chain], "b_words": [j - ob for _, j in chain]})
    pairs.sort(key=lambda p: (-p["score"], p["a"], p["b"], p["a_span"]))
    return {"pairs": pairs, "by_chance": int(sum(s >= limit for s in chance)), "limit": float(limit), "found_before_filter": len(found)}

