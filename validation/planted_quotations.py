"""How many planted quotations does the search for shared passages find?

Passages are cut from texts of a corpus, changed, and put into texts by other authors. A passage counts as found if a result covers half of it on both sides.
Usage: python validation/planted_quotations.py CORPUS [texts per period]. The texts stay where they are; only counts are written.
"""
import csv
import random
import sys
from pathlib import Path

from gtrdh import db, study
from gtrdh.themes import reuse

LENGTHS, CHANGES, EACH = (5, 8, 12, 20), (0.0, 0.2, 0.4), 25


def changed(words, share, stock, rng):
    out = []
    for w in words:
        if rng.random() >= share:
            out.append(w)
            continue
        kind = rng.choice(("ending", "other", "gone", "more"))
        out += [w[:max(3, len(w) - 2)] + "ებით"] if kind == "ending" else [rng.choice(stock)] if kind == "other" else [] if kind == "gone" else [w, rng.choice(stock)]
    return out


def main(corpus, most=12):
    rows = []
    with db.connect() as c:
        members = study.corpus_members(c, study.corpus_version(c, corpus)[0])
        for period in ("old", "middle", "new"):
            chosen = sorted((m for m in members if (m["labels"] or {}).get("period") == period and m["words"] > 2000), key=lambda m: m["document"])
            random.Random(1).shuffle(chosen)
            texts = [study.load(c, m["tokenization"]).series()[:20000] for m in chosen[:most]]
            rng, stock = random.Random(2), [w for t in texts for w in t[::50]]
            before = {(p["a"], p["b"]) for p in reuse.find(texts)["pairs"]}
            for share in CHANGES:
                new, planted = [list(t) for t in texts], []
                for n in LENGTHS:
                    for _ in range(EACH):
                        a, b = rng.sample(range(len(texts)), 2)
                        i = rng.randrange(len(texts[a]) - n)
                        planted.append((n, a, texts[a][i:i + n], b, changed(texts[a][i:i + n], share, stock, rng)))
                spots = {b: sorted(rng.sample(range(100, len(texts[b]) - 100, 60), sum(p[3] == b for p in planted)), reverse=True) for b in range(len(texts))}
                where = []
                for n, a, source, b, copy in planted:  # from the end of each text to its beginning, so that places stay
                    k = spots[b].pop(0)
                    new[b][k:k] = [("planted", len(where), w) for w in copy]
                    where.append((n, a, source, b))
                marks = [[w[1] if isinstance(w, tuple) else None for w in t] for t in new]
                plain = [[w[2] if isinstance(w, tuple) else w for w in t] for t in new]
                found = [set() for _ in where]
                for p in reuse.find(plain)["pairs"]:
                    for side, other, words in (("b", "a", p["b_words"]), ("a", "b", p["a_words"])):
                        hit = [marks[p[side]][w] for w in words]
                        for k in {x for x in hit if x is not None}:
                            if where[k][1] == p[other] and 2 * hit.count(k) >= min(where[k][0], 8):
                                found[k].add(1)
                for n in LENGTHS:
                    k = [bool(f) for f, x in zip(found, where) if x[0] == n]
                    rows.append({"period": period, "texts": len(texts), "words": sum(map(len, texts)), "length": n, "words_changed": share, "planted": len(k), "found": sum(k)})
                    print(rows[-1], flush=True)
            print(period, len(before), "pairs of texts shared something before")
    out = Path(__file__).parent / "results" / "planted_quotations.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 12)
