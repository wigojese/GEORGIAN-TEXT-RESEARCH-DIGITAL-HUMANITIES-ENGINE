"""Tests and intervals over texts. The text, or the author, is the unit; words are never treated as independent."""
from itertools import combinations
from math import comb

import numpy as np

EXACT_LIMIT = 20_000


def permutation_many(a, b, *, permutations=9999, seed=0) -> tuple[list, list]:
    """Two-sided p for the difference of means, one per column, and the same corrected for the number of columns.

    The corrected p asks how often the largest difference among all columns, in units of the spread of its column, is at least as large when the
    group labels are shuffled. Unlike a multiplication by the number of columns it keeps its power when there are thousands of them.
    All arrangements are tried when there are few, random ones otherwise.
    """
    x = np.vstack([np.asarray(a, float), np.asarray(b, float)])
    n, k = len(x), len(a)
    centred = x - x.mean(0)
    spread = centred.std(0)
    centred = np.divide(centred, spread, out=np.zeros_like(centred), where=spread > 1e-12) * (1 / k + 1 / (n - k))
    seen = np.abs(centred[:k].sum(0))
    slack = 1e-12 + 1e-9 * seen
    exact = comb(n, k) <= EXACT_LIMIT
    hits, hits_of_any, total = np.zeros(x.shape[1]), np.zeros(x.shape[1]), 0
    if exact:
        rows = np.array(list(combinations(range(n), k)))
    else:
        rng = np.random.default_rng(seed)
        rows = np.argsort(rng.random((permutations, n)), axis=1)[:, :k]
    for start in range(0, len(rows), 500):
        part = rows[start:start + 500]
        member = np.zeros((len(part), n))
        np.put_along_axis(member, part, 1.0, axis=1)
        shuffled = np.abs(member @ centred)
        hits += (shuffled >= seen - slack).sum(0)
        hits_of_any += len(part) - np.searchsorted(np.sort(shuffled.max(1)), seen - slack, side="left")
        total += len(part)
    share = (lambda h: (h / total).tolist()) if exact else (lambda h: ((h + 1) / (total + 1)).tolist())
    return share(hits), share(hits_of_any)


def bootstrap_difference(a, b, *, samples=2000, seed=0, level=0.95):
    """Percentile interval of the difference of means, drawing texts with replacement."""
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a[rng.integers(0, len(a), (samples, len(a)))].mean(1) - b[rng.integers(0, len(b), (samples, len(b)))].mean(1)
    return tuple(float(v) for v in np.quantile(d, [(1 - level) / 2, (1 + level) / 2]))


def adjusted_rand(a, b) -> float | None:
    """Agreement of two groupings; 0 is what chance gives, 1 is full agreement."""
    pairs = lambda counts: sum(comb(c, 2) for c in counts)
    table: dict = {}
    for x, y in zip(a, b):
        table[x, y] = table.get((x, y), 0) + 1
    ra, rb = {}, {}
    for (x, y), n in table.items():
        ra[x], rb[y] = ra.get(x, 0) + n, rb.get(y, 0) + n
    total = comb(len(a), 2)
    if not total:
        return None
    expected, top = pairs(ra.values()) * pairs(rb.values()) / total, (pairs(ra.values()) + pairs(rb.values())) / 2
    return 1.0 if top == expected else (pairs(table.values()) - expected) / (top - expected)


def wilson(k: int, n: int, z=1.959964):
    """95 percent score interval of a share. It stays honest for few trials and for shares of 0 and 1."""
    if not n:
        return None, None
    p, w = k / n, z * z / n
    half = z * (p * (1 - p) / n + w / (4 * n)) ** 0.5
    return max(0.0, (p + w / 2 - half) / (1 + w)), min(1.0, (p + w / 2 + half) / (1 + w))
