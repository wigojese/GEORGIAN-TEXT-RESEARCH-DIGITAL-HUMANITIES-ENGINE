"""Alignment of witnesses against a known truth, beside CollateX 2.3 (pip install collatex).

Stretches of stored texts are copied with planted changes, so it is known which words belong together.
Usage: python validation/collation_known_changes.py CORPUS [stretches]. Only counts are written.
"""
import csv
import json
import random
import sys
import time
from pathlib import Path

import collatex

from gtrdh import db, study
from gtrdh.editing import collate

CHANGES = (0.05, 0.15, 0.3)
LENGTH = 200


def copy(words, share, rng):
    """(new words, for each the number of the word it comes from or None)"""
    out, i = [], 0
    while i < len(words):
        r = rng.random()
        if r > share:
            out.append((words[i], i))
        else:
            kind = rng.choice(("ending", "other", "gone", "more", "swap", "phrase"))
            if kind == "ending":
                out.append((words[i][:max(2, len(words[i]) - 2)] + rng.choice(("ითა", "სა", "ნი", "მან")), i))
            elif kind == "other":
                out.append((rng.choice(words), i))
            elif kind == "more":
                out += [(words[i], i), (rng.choice(words), None)]
            elif kind == "swap" and i + 1 < len(words):
                out += [(words[i + 1], None), (words[i], i)]      # one half of a swap cannot be aligned in a row
                i += 1
            elif kind == "phrase":
                i += 3
        i += 1
    return out


def ours(w):
    return [{s: c[s] for s in c} for c in collate.collate(w)["columns"]]


def theirs(w):
    t = collatex.collate({"witnesses": [{"id": s, "tokens": [{"t": x + " ", "n": x, "i": i} for i, x in enumerate(ws)]} for s, ws in w.items()]}, output="json", segmentation=False)
    t = json.loads(t)
    rows = dict(zip(t["witnesses"], t["table"]))
    return [{s: rows[s][k][0]["i"] for s in rows if rows[s][k]} for k in range(len(next(iter(rows.values()))))]


def main(corpus, many=6):
    rows = []
    with db.connect() as c:
        members = study.corpus_members(c, study.corpus_version(c, corpus)[0])
        for period in ("old", "middle", "new"):
            chosen = sorted((m for m in members if (m["labels"] or {}).get("period") == period and m["words"] > 2000), key=lambda m: m["document"])
            random.Random(1).shuffle(chosen)
            for share in CHANGES:
                score = {n: [0, 0, 0, 0.0] for n in ("gtrdh", "collatex")}
                for k, m in enumerate(chosen[:many]):
                    rng = random.Random(k)
                    ws = study.load(c, m["tokenization"]).series()
                    i = rng.randrange(len(ws) - LENGTH)
                    ws = ws[i:i + LENGTH]
                    b, d = copy(ws, share, rng), copy(ws, share, rng)
                    w = {"A": ws, "B": [x for x, _ in b], "C": [x for x, _ in d]}
                    truth = {(s, j, i) for s, y in (("B", b), ("C", d)) for j, (_, i) in enumerate(y) if i is not None}
                    for name, f in (("gtrdh", ours), ("collatex", theirs)):
                        t = time.time()
                        table = f(w)
                        got = {(s, col[s], col["A"]) for col in table for s in "BC" if s in col and "A" in col}
                        q = score[name]
                        q[0] += len(got & truth)
                        q[1] += len(got)
                        q[2] += len(truth)
                        q[3] += time.time() - t
                for name, (hit, got, true, sec) in score.items():
                    rows.append({"period": period, "words_changed": share, "program": name, "pairs": true, "found": round(hit / true, 4), "right": round(hit / got, 4), "seconds": round(sec, 2)})
                    print(rows[-1], flush=True)
    with open(Path(__file__).parent / "results" / "collation_known_changes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6)
