"""How often do the tests of the program see something where nothing is? Usage: false_alarms.py texts.json out-directory [seed]

Every trial is built so that the right answer is "no": groups drawn by lot, words of two different novels, texts whose order is broken.
A test at 5 percent should then speak up in at most about 5 of 100 trials.
"""
import json
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from known_authors import write

from gtrdh.analysis import lexical as lx
from gtrdh.analysis import stats
from gtrdh.characters import network
from gtrdh.preprocessing.tokenize import tokenize
from gtrdh.themes import reuse, topics

TRIALS = 100


def load(path):
    return [t | {"words": [w.form for w in tokenize(t["text"], t["period"]) if w.kind == "word"]} for t in json.loads(Path(path).read_text(encoding="utf-8"))]


def row(test, setup, k, n, note=""):
    low, high = stats.wilson(k, n)
    return {"test": test, "setup": setup, "alarms": k, "trials": n, "share": k / n, "low": low, "high": high, "note": note}


def keywords(job):
    """New prose. The groups are drawn by lot, so no word can really set them apart."""
    prose, how, size, seed = job
    rng, alarms, words, inside, checked = np.random.default_rng(seed), 0, 0, 0, 0
    authors = sorted({t["author"] for t in prose})
    for trial in range(TRIALS):
        if how == "texts of one author":
            pool = [t["words"] for t in prose if t["author"] == "ვაჟა-ფშაველა"]
            order = rng.permutation(len(pool))[:2 * size]
            a, b = [pool[i] for i in order[:size]], [pool[i] for i in order[size:]]
        else:                                          # authors are drawn into two groups; every text of an author goes with them
            side = set(rng.permutation(authors)[:len(authors) // 2])
            if how == "authors, one vote each":
                merged = {x: [w for t in prose if t["author"] == x for w in t["words"]] for x in authors}
                a, b = [w for x, w in merged.items() if x in side], [w for x, w in merged.items() if x not in side]
            else:
                a, b = [t["words"] for t in prose if t["author"] in side], [t["words"] for t in prose if t["author"] not in side]
        r = lx.keywords(a, b, permutations=1999, seed=trial, limit=500)
        found = [w for w in r["words"] if w["p_adjusted"] is not None and w["p_adjusted"] < 0.05]
        alarms, words = alarms + bool(found), words + len(found)
        shown = [w for w in r["words"] if w["low"] is not None]
        inside, checked = inside + sum(w["low"] <= 0 <= w["high"] for w in shown), checked + len(shown)
    n = f"{size} against {size}" if how == "texts of one author" else f"{len(authors)} authors"
    return [row("keywords", f"{how}, {n}", alarms, TRIALS, f"{words} words in all trials"),
            {"test": "interval of the difference holds zero", "setup": f"{how}, {n}", "alarms": checked - inside, "trials": checked, "share": 1 - inside / checked, "low": None, "high": None, "note": "highest ranked 300 words; they are chosen because they differ, so more than 5 percent is expected"}]


def power(job):
    """Groups by lot, but one word is made more frequent in one of them. How often is it found? Large groups take texts of all authors."""
    prose, size, factor, rate, seed = job
    rng, hits = np.random.default_rng(seed), 0
    pool = [t["words"] for t in prose if size > 7 or t["author"] == "ვაჟა-ფშაველა"]
    for trial in range(TRIALS):
        order = rng.permutation(len(pool))[:2 * size]
        texts = [list(pool[i]) for i in order]
        for i, t in enumerate(texts):
            for k in rng.integers(0, len(t), rng.poisson(len(t) * rate / 1e4 * (factor if i < size else 1))):
                t[k] = "ჩართულისიტყვა"
        r = lx.keywords(texts[:size], texts[size:], permutations=1999, seed=trial, limit=500)
        hits += any(w["word"] == "ჩართულისიტყვა" and w["p_adjusted"] < 0.05 for w in r["words"])
    return [row("keywords, a real difference is found", f"{size} against {size} texts, {rate} per 10,000 words against {factor} times as many", hits, TRIALS)]


def clustered(words, rng, how_many):
    """Words that stand in clusters, as names of characters do: between 8 and 80 places and in the most uneven third."""
    unit = [words[i:i + 100] for i in range(0, len(words), 100)]
    where: dict = {}
    for i, u in enumerate(unit):
        for w in set(u):
            where.setdefault(w, []).append(i)
    count = Counter(words)
    pool = sorted((len(p) / count[w], w) for w, p in where.items() if 8 <= len(p) <= 80)
    names = [w for _, w in pool[:max(how_many, len(pool) // 3)]]
    return [where[w] for w in rng.permutation(sorted(names))[:how_many]], len(unit)


def together(job):
    """Words of one novel against words of another: they cannot know of each other. Both stand in clusters."""
    a, b, seed = job
    rng = np.random.default_rng(seed)
    (x, n), (y, m) = clustered(a["words"], rng, 25), clustered(b["words"], rng, 25)
    size, alarms, naive, trials = min(n, m), 0, 0, 0
    for p in x:
        for q in y:
            units: list[set] = [set() for _ in range(size)]
            for i in p:
                if i < size:
                    units[i].add("a")
            for i in q:
                if i < size:
                    units[i].add("b")
            na, nb = sum("a" in u for u in units), sum("b" in u for u in units)
            if min(na, nb) < 5:
                continue
            trials += 1
            for r in network.pairs(units):
                alarms += r["p"] < 0.05
                from scipy.stats import hypergeom
                naive += hypergeom.sf(r["together"] - 1, size, na, nb) < 0.05
    return alarms, naive, trials


def broken(job):
    """Shared passages between texts whose order is broken in the second one. What is still found is not a quotation."""
    texts, how, seed = job
    rng, out = np.random.default_rng(seed), []
    half = set(rng.permutation(len(texts))[:len(texts) // 2].tolist())
    for i, t in enumerate(texts):
        w = t["words"]
        if i in half:
            if how == "words in reverse order":
                w = w[::-1]
            else:
                w = [x for k in range(0, len(w), 20) for x in rng.permutation(w[k:k + 20]).tolist()]
        out.append(w)
    r = reuse.find(out, seed=seed)
    cross = [p for p in r["pairs"] if (p["a"] in half) != (p["b"] in half)]
    plain = reuse.find([t["words"] for t in texts], seed=seed)
    real = [p for p in plain["pairs"] if (p["a"] in half) != (p["b"] in half)]
    strong = lambda x: sum(p["class"] != "shared_expression" for p in x)
    return [{"test": "shared passages", "setup": how, "alarms": len(cross), "trials": len(real), "share": len(cross) / max(len(real), 1), "low": None, "high": None,
             "note": f"trials: passages between the same texts unbroken; above the class shared_expression: {strong(cross)} against {strong(real)}"}]


def noise_topics(job):
    """All words of the corpus dealt out by lot: every stretch then has the same subjects, and no topic should hold."""
    texts, seed = job
    rng = np.random.default_rng(seed)
    deck = rng.permutation(np.array([w for t in texts for w in t["words"]], dtype=object))
    ends = np.cumsum([0] + [len(t["words"]) for t in texts])
    r = topics.fit([deck[a:b].tolist() for a, b in zip(ends, ends[1:])], [t["author"] for t in texts], model="nmf", topics=12, chunk=500, stem=5, frequent=150, min_texts=3, resamples=5, seed=seed)
    good = sum(t["coherence"] > max(2 * r["chance_coherence"], 0.1) and (t["stability"] or 0) >= 0.6 for t in r["topics"])
    return [row("topics that hold", "words of all texts dealt out by lot", good, len(r["topics"]))]


def main(path, out, seed=1):
    texts = load(path)
    prose = [t for t in texts if t["genre"] == "prose" and t["period"] == "new" and len(t["words"]) >= 1000]
    long = [t for t in prose if len(t["words"]) >= 15000]
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(keywords, (prose, h, z, seed)) for h, z in (("texts of one author", 5), ("texts of one author", 7), ("texts of authors drawn into groups", 0), ("authors, one vote each", 0))]
        jobs += [pool.submit(power, (prose, z, f, r, seed)) for z in (7,) for f in (2, 4, 8) for r in (10, 40)] + [pool.submit(power, (prose, 20, f, r, seed)) for f in (2, 4) for r in (10, 40)]
        jobs += [pool.submit(broken, (texts, h, seed)) for h in ("words in reverse order", "words mixed inside each 20")] + [pool.submit(noise_topics, (prose, seed))]
        pairs = [pool.submit(together, (a, b, seed + i)) for i, (a, b) in enumerate((a, b) for x, a in enumerate(long) for b in long[x + 1:] if a["author"] != b["author"])]
        rows = [r for j in jobs for r in j.result()]
        got = [j.result() for j in pairs]
    for name, k in (("together, places slid along the text", 0), ("together, places taken as independent (not used in the program)", 1)):
        rows.append(row(name, f"clustered words of {len(long)} novels, {len(got)} pairs of novels", sum(g[k] for g in got), sum(g[2] for g in got), "stretches of 100 words; pairs of words from the same novels are not independent, so the interval is too narrow"))
    out.mkdir(parents=True, exist_ok=True)
    write(out / "false-alarms.csv", rows)
    for r in rows:
        print(r["test"], "|", r["setup"], "|", r["alarms"], "/", r["trials"], f"{r['share']:.3f}", "|", r["note"])


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1)
