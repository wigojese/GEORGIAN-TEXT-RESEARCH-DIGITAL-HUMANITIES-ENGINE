"""How well do distances and limits work on Georgian stories of known authors? Usage: known_authors.py texts.json out-directory"""
import csv
import json
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np

from gtrdh.analysis import stats
from gtrdh.analysis import stylometry as st
from gtrdh.preprocessing.tokenize import tokenize

SETS = [("words", 1, 100), ("words", 1, 200), ("words", 1, 500), ("words", 1, 1000), ("characters", 3, 500), ("characters", 3, 2000), ("characters", 4, 2000)]
LENGTHS = (0, 1000, 2000, 5000)        # words per text; 0 is the whole text
SHORTEST = 1000


def load(path):
    texts = []
    for t in json.loads(Path(path).read_text(encoding="utf-8")):
        words = [w.form for w in tokenize(t["text"], "new") if w.kind == "word"]
        if len(words) >= SHORTEST:
            texts.append((t["author"], words))
    several = {a for a, n in Counter(a for a, _ in texts).items() if n > 1}
    return [t for t in texts if t[0] in several]


def sample(texts, size):
    long = [t for t in texts if len(t[1]) >= size]
    several = {a for a, n in Counter(a for a, _ in long).items() if n > 1}
    rng, out = np.random.default_rng(1), []
    for a, w in (t for t in long if t[0] in several):
        k = int(rng.integers(0, len(w) - size + 1)) if size else 0
        out.append((a, w[k:k + size] if size else w))
    return [w for _, w in out], [a for a, _ in out]


def nearest(job):
    texts, size, (kind, n, top) = job
    words, labels = sample(texts, size)
    counts = [st.features(w, kind, n) for w in words]
    table, rows = st.Table.build(counts, top), []
    for metric in st.METRICS:
        r = st.leave_one_out(counts, labels, n=top, metric=metric)
        d = st.distances(table.values, metric)
        groups = {m: stats.adjusted_rand(labels, st.cut(st.cluster(d, m), len(set(labels)))) for m in ("average", "ward")}
        rows.append({"words_per_text": size or "all", "features": f"{kind}:{n}:{top}", "distance": metric, "texts": r["texts"], "authors": len(set(labels)), "right": r["correct"], "accuracy": r["accuracy"], "mean_by_author": r["mean_by_author"],
                     "largest_author_share": r["majority_share"], "p": r["p"], "adjusted_rand_average": groups["average"], "adjusted_rand_ward": groups["ward"]})
    return rows


def limits(job):
    texts, size, (kind, n, top), metric = job
    words, labels = sample(texts, size)
    r = st.calibrate([st.features(w, kind, n) for w in words], labels, n=top, metric=metric, seed=1)
    return {"words_per_text": size or "all", "features": f"{kind}:{n}:{top}", "distance": metric, **r}


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows)


if __name__ == "__main__":
    texts, out = load(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        write(out / "nearest-author.csv", [r for rows in pool.map(nearest, [(texts, z, s) for z in LENGTHS for s in SETS]) for r in rows])
        write(out / "limits.csv", list(pool.map(limits, [(texts, z, s, m) for z in LENGTHS for s in (SETS[1], SETS[2], SETS[4], SETS[6]) for m in ("delta", "cosine-delta")])))
