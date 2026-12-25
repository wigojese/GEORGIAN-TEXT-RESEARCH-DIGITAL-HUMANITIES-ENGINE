"""Do proposed borders meet the chapters of the author? Works whose text has chapter headings are the test.

Usage: chapter_borders.py texts.json results-directory     (a list of objects with author, title, period, text)
The weights are always learned without any work of the author who is tested.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from gtrdh.narrative import divisions as dv

KEYS = list(dv.WEIGHTS)


def read(path):
    works = []
    for w in json.loads(Path(path).read_text(encoding="utf-8")):
        text, heads, parts, gold = w["text"], dict(dv.headings(w["text"])), [], set()
        for s, e in dv.paragraphs(text):
            if s in heads:
                gold.add(len(parts))
                s = heads[s]
            if text[s:e].strip():
                parts.append(text[s:e].strip())
        gold = sorted(g for g in gold if 0 < g < len(parts))
        if len(gold) >= 3 and len(parts) >= 5 * len(gold):
            raw, before = dv.signals(parts)
            y = np.zeros(len(parts) - 1)
            y[np.array(gold) - 1] = 1
            works.append({**w, "x": np.column_stack([dv._z(raw[k]) for k in KEYS]), "y": y, "before": before, "gold": gold})
    return works


def fit(works, strength=5.0):
    x = np.vstack([np.column_stack([np.ones(len(w["y"])), w["x"]]) for w in works])
    y = np.concatenate([w["y"] for w in works])
    weight = np.concatenate([np.full(len(w["y"]), 1 / len(w["y"])) for w in works])     # every work counts once
    weight *= len(y) / weight.sum()

    def loss(b):
        t = x @ b
        return (weight * (np.logaddexp(0, t) - y * t)).sum() + strength * (b[1:] ** 2).sum(), x.T @ (weight * (1 / (1 + np.exp(-t)) - y)) + 2 * strength * np.r_[0, b[1:]]
    return minimize(loss, np.zeros(x.shape[1]), jac=True).x[1:]


def main():
    works, out, rng, rows = read(sys.argv[1]), Path(sys.argv[2]), np.random.default_rng(1), []
    for author in sorted({w["author"] for w in works}):
        weights = fit([w for w in works if w["author"] != author])
        for w in (w for w in works if w["author"] == author):
            gold, before, k, score = w["gold"], w["before"], len(w["gold"]), w["x"] @ weights
            gap = min(200, before[-1] / (k + 1) / 3)
            even = sorted({int(np.argmin(np.abs(before[1:-1] - before[-1] * (j + 1) / (k + 1)))) + 1 for j in range(k)})
            tries = {"signals, number known": [dv.choose(score, before, k, gap)], "signals, number unknown": [dv.choose(score, before, 0, min(200, before[-1] / 12))], "equal lengths": [even],
                     "random": [dv.choose(rng.random(len(score)), before, k, gap) for _ in range(20)]}
            for method, found in tries.items():
                a = [dv.agreement(f, gold, before, 0) for f in found]
                rows.append({"title": w["title"], "author": author, "period": w["period"], "chapters": k, "method": method, "proposed": np.mean([len(f) for f in found]), **{m: round(float(np.mean([x[m] or 0 for x in a])), 3) for m in ("found", "right", "window_diff")}})
    with open(out / "chapter_borders.csv", "w", encoding="utf-8", newline="") as f:
        c = csv.DictWriter(f, rows[0])
        c.writeheader()
        c.writerows(rows)
    print(len(works), "works,", len({w["author"] for w in works}), "authors. Weights on all:", dict(zip(KEYS, fit(works).round(2).tolist())))
    for method in dict.fromkeys(r["method"] for r in rows):
        print(method, {m: round(float(np.mean([r[m] for r in rows if r["method"] == method])), 3) for m in ("found", "right", "window_diff")})


if __name__ == "__main__":
    main()
