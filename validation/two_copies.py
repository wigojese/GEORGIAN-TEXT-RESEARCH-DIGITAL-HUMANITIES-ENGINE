"""One work in two digital copies: how much do the numbers move? Usage: two_copies.py texts.json wikisource.json out-directory

The first copy is from the private collection, the second from Georgian Wikisource. Most pairs go back to one edition and differ by typing;
some differ by edition. The distance between two copies is set beside the distance to the nearest other work.
"""
import json
import sys
from pathlib import Path

import numpy as np
from known_authors import write
from unseen_authors import fourwords

from gtrdh.analysis import lexical as lx
from gtrdh.analysis import stylometry as st
from gtrdh.preprocessing.tokenize import tokenize


def words(text):
    return [w.form for w in tokenize(text, "new") if w.kind == "word"]


def main(path, known, out):
    wiki = [t | {"words": words(t["text"]), "four": fourwords(t["text"])} for t in json.loads(Path(known).read_text(encoding="utf-8"))]
    pairs = []
    for t in json.loads(Path(path).read_text(encoding="utf-8")):
        w, four = words(t["text"]), fourwords(t["text"])
        if len(w) < 1000 or not four:
            continue
        for o in wiki:
            both = len(four & o["four"]) / len(four | o["four"])
            if both > 0.5 and 0.95 < len(w) / len(o["words"]) < 1.05:      # the same work, whole in both copies
                pairs.append((t, w, o["words"], both))
    a, b = [p[1] for p in pairs], [p[2] for p in pairs]
    n = len(pairs)
    counts = [st.features(x, "words") for x in a + b]
    d = st.distances(st.Table.build(counts, 200).values, "cosine-delta")
    rows = []
    for i, (t, x, y, both) in enumerate(pairs):
        others = [d[i, j] for j in range(2 * n) if j not in (i, n + i)]
        p, q = lx.diversity(x), lx.diversity(y)
        top = lambda w: {k for k, _ in sorted(st.features(w, "words").items(), key=lambda z: (-z[1], z[0]))[:50]}
        rows.append({"title": t["title"], "author": t["author"], "words": len(x), "words_other_copy": len(y), "shared_sequences_of_four": both, "distance_of_copies": d[i, n + i], "distance_to_nearest_other_work": min(others),
                     "mattr": p["mattr"], "mattr_other_copy": q["mattr"], "yule_k": p["yule_k"], "yule_k_other_copy": q["yule_k"], "same_among_50_most_frequent": len(top(x) & top(y))})
    write(out / "two-copies.csv", rows)
    col = lambda k: np.array([r[k] for r in rows])
    ma, mb = col("mattr"), col("mattr_other_copy")
    print(n, "works; identical in at least 99% of sequences:", int((col("shared_sequences_of_four") > 0.99).sum()))
    print("nearest text is the other copy:", int((col("distance_of_copies") < col("distance_to_nearest_other_work")).sum()), "of", n)
    print("distance of copies: median", np.median(col("distance_of_copies")).round(3), "largest", col("distance_of_copies").max().round(3), "| nearest other work: median", np.median(col("distance_to_nearest_other_work")).round(3))
    print("mattr: median change", np.median(abs(ma - mb)).round(4), "largest", abs(ma - mb).max().round(4), "| spread between works (sd)", ma.std(ddof=1).round(4))
    for r in sorted(rows, key=lambda r: r["shared_sequences_of_four"])[:6]:
        print({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
