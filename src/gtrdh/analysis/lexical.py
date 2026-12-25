"""Word statistics. Input: lists of words, or lists of sentences that are lists of words."""
import math
from collections import Counter

import numpy as np

from . import stats

MIN_GROUP = 5                          # texts per group below which nothing is tested


def per_10k(count: int, words: int) -> float:
    return 10_000 * count / words if words else 0.0


def dispersion(counts, sizes) -> dict:
    """Gries's DP: half the sum of the differences between expected and observed shares. 0 is even, near 1 is clumped. DPnorm divides by its maximum."""
    n, total = sum(counts), sum(sizes)
    out = {"range": sum(c > 0 for c in counts), "parts": len(sizes), "dp": None, "dp_norm": None}
    if len(sizes) > 1 and n and total:
        dp = 0.5 * sum(abs(c / n - s / total) for c, s in zip(counts, sizes))
        out["dp"], out["dp_norm"] = dp, dp / (1 - min(sizes) / total)
    return out


def diversity(words, window=500) -> dict:
    n, c = len(words), Counter(words)
    spectrum = Counter(c.values())
    out = {"words": n, "types": len(c), "hapax": spectrum[1], "hapax_share": spectrum[1] / len(c) if c else None, "ttr": len(c) / n if n else None,
           "window": window, "mattr": None, "yule_k": 1e4 * (sum(i * i * v for i, v in spectrum.items()) - n) / n ** 2 if n else None}
    if n >= window:
        inside = Counter(words[:window])
        total = len(inside)
        for i in range(window, n):
            inside[words[i]] += 1
            old = words[i - window]
            inside[old] -= 1
            if not inside[old]:
                del inside[old]
            total += len(inside)
        out["mattr"] = total / (n - window + 1) / window
    return out


def lengths(values) -> dict:
    if not values:
        return {"count": 0, "mean": None, "median": None, "sd": None, "max": None}
    a = np.asarray(values, float)
    return {"count": len(values), "mean": float(a.mean()), "median": float(np.median(a)), "sd": float(a.std(ddof=1)) if len(a) > 1 else None, "max": int(a.max())}


def ngrams(sentences, n: int) -> Counter:
    return Counter(tuple(s[i:i + n]) for s in sentences for i in range(len(s) - n + 1))


def repeated_phrases(sentences, shortest=3, longest=8, min_count=2) -> list[dict]:
    """Word sequences that return. A shorter one is listed only if it also occurs outside every longer one."""
    longer, out = Counter(), []
    for n in range(longest + 1, shortest - 1, -1):
        now = Counter({g: c for g, c in ngrams(sentences, n).items() if c >= min_count})
        if n <= longest:
            covered = Counter()
            for g, c in longer.items():
                for part in {g[:-1], g[1:]}:
                    covered[part] = max(covered[part], c)
            out += [{"phrase": " ".join(g), "words": n, "count": c} for g, c in now.items() if c > covered[g]]
        longer = now
    return sorted(out, key=lambda r: (-r["count"], -r["words"], r["phrase"]))


def log_likelihood(o1, n1, o2, n2) -> float:
    e1, e2 = n1 * (o1 + o2) / (n1 + n2), n2 * (o1 + o2) / (n1 + n2)
    return 2 * sum(o * math.log(o / e) for o, e in ((o1, e1), (o2, e2)) if o)


def collocates(sentences, node, span=5, min_count=3) -> list[dict]:
    """Words within `span` words of the node, inside one sentence. A word is counted once per node occurrence and place."""
    total, freq, near, places, nodes = 0, Counter(), Counter(), 0, 0
    for s in sentences:
        total += len(s)
        freq.update(s)
        for i, w in enumerate(s):
            if w in node:
                nodes += 1
                around = [x for x in s[max(0, i - span):i] + s[i + 1:i + 1 + span] if x not in node]
                places += len(around)
                near.update(around)
    out = []
    rest = total - nodes
    for w, k in near.items():
        if k >= min_count:
            e = places * freq[w] / rest
            out.append({"word": w, "together": k, "count": freq[w], "node_count": nodes, "expected": e, "mi": math.log2(k / e), "log_dice": 14 + math.log2(2 * k / (nodes + freq[w])),
                        "log_likelihood": log_likelihood(k, places, freq[w] - min(k, freq[w]), max(rest - places, 1)) * (1 if k >= e else -1)})
    return sorted(out, key=lambda r: (-r["log_dice"], r["word"]))


def tf_idf(texts) -> list[dict]:
    df = Counter(w for t in texts for w in set(t))
    return [{w: c / len(t) * math.log(len(texts) / df[w]) for w, c in Counter(t).items()} for t in texts]


def _segments(texts, size):
    for t in texts:
        full = [t[i:i + size] for i in range(0, len(t) - size + 1, size)]
        yield from (set(s) for s in (full or [t]))


def zeta(target, comparison, segment=1000) -> dict[str, float]:
    """Burrows's Zeta as a difference: share of target segments with the word minus share of comparison segments with it. A rest shorter than a segment is left out."""
    a, b = list(_segments(target, segment)), list(_segments(comparison, segment))
    ca, cb = Counter(w for s in a for w in s), Counter(w for s in b for w in s)
    return {w: ca[w] / len(a) - cb[w] / len(b) for w in ca.keys() | cb.keys()}


def keywords(target, comparison, *, segment=1000, min_texts=3, permutations=9999, seed=0, limit=2000) -> dict:
    """Words that set one group of texts apart. Ranked by Zeta, tested on the relative frequencies of whole texts."""
    warnings, z = [], zeta(target, comparison, segment)
    texts = [Counter(t) for t in target], [Counter(t) for t in comparison]
    sizes = [len(t) for t in target], [len(t) for t in comparison]
    df = Counter(w for g in texts for t in g for w in t)
    # The choice of words to test looks only at how many texts have them, not at which group: the test stays honest.
    words = sorted((w for w in df if df[w] >= min_texts), key=lambda w: (-df[w], w))[:limit] if min(map(len, texts)) >= MIN_GROUP else sorted(df)
    rel = [np.array([[per_10k(t[w], n) for w in words] for t, n in zip(g, s)]) for g, s in zip(texts, sizes)]
    tested = min(map(len, texts)) >= MIN_GROUP
    if tested:
        p = stats.permutation_p(rel[0], rel[1], permutations=permutations, seed=seed)
        adjusted = stats.holm(p)
    else:
        warnings.append(f"Groups of {len(target)} and {len(comparison)} texts are described and not tested: at least {MIN_GROUP} texts on each side are needed")
        p = adjusted = [None] * len(words)
    if tested and min(map(len, texts)) < 10:
        warnings.append("Fewer than ten texts in a group: treat the p-values with caution")
    pooled = [sum(g, Counter()) for g in texts]
    order = sorted(range(len(words)), key=lambda i: (-abs(z.get(words[i], 0)), words[i]))
    out = []
    for rank, i in enumerate(order):
        w = words[i]
        low, high = stats.bootstrap_difference(rel[0][:, i], rel[1][:, i], seed=seed) if tested and rank < 300 else (None, None)
        out.append({"word": w, "zeta": z.get(w, 0.0), "target_per_10k": float(rel[0][:, i].mean()), "comparison_per_10k": float(rel[1][:, i].mean()),
                    "difference": float(rel[0][:, i].mean() - rel[1][:, i].mean()), "low": low, "high": high, "target_texts": int((rel[0][:, i] > 0).sum()), "comparison_texts": int((rel[1][:, i] > 0).sum()),
                    "p": p[i], "p_adjusted": adjusted[i], "log_likelihood": log_likelihood(pooled[0][w], sum(sizes[0]), pooled[1][w], sum(sizes[1]))})
    return {"words": out, "tested": len(words) if tested else 0, "warnings": warnings}
