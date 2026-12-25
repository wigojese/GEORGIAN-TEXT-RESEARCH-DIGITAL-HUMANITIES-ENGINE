"""Authorship on works that took no part in building the method. Usage: unseen_authors.py texts.json wikisource.json out-directory

The rule for naming an author was made while looking at 108 stories from Wikisource. Here the limits are set on works that are also in that
collection ("seen") and the rule is applied, unchanged, to works that are not ("unseen"). Verse and old prose are tried separately.
"""
import json
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from known_authors import write

from gtrdh.analysis import stylometry as st
from gtrdh.analysis.stats import wilson
from gtrdh.preprocessing.tokenize import tokenize

SETS = [("words", 1, 200), ("words", 1, 500)]                    # the default of the program
METRIC, SHORTEST, NOBODY = "cosine-delta", 1000, "უცნობი"


def fourwords(text):
    w = re.findall("[ა-ჰ]+", text)
    return set(zip(w, w[1:], w[2:], w[3:]))


def load(path, known):
    seen = [fourwords(t["text"]) for t in json.loads(Path(known).read_text(encoding="utf-8"))]
    out = []
    for t in json.loads(Path(path).read_text(encoding="utf-8")):
        words = [w.form for w in tokenize(t["text"], t["period"]) if w.kind == "word"]
        if len(words) >= SHORTEST:
            mine = fourwords(t["text"])
            out.append(t | {"words": words, "seen": any(len(mine & s) > 0.2 * min(len(mine), len(s)) for s in seen if s)})
    return out


def one(job):
    """One unseen work against all others, with and without the other works of its author."""
    texts, i, spec, limits = job
    kind, n, top = spec
    me, rows = texts[i], []
    for trial in ("author present", "author absent"):
        others = [t for j, t in enumerate(texts) if j != i and (trial == "author present" or t["author"] != me["author"])]
        if trial == "author present" and me["author"] not in {t["author"] for t in others}:
            continue
        s = st.compare([st.features(t["words"], kind, n) for t in others], [t["author"] for t in others], st.features(me["words"], kind, n), n=top, metric=METRIC, seed=i)
        v, who = st.verdict(s, limits)
        rows.append({"test": "unseen works", "features": f"{kind}:{n}:{top}", "trial": trial, "title": me["title"], "author": me["author"], "words": len(me["words"]), "verdict": v, "named": who[0] if v == "consistent" else "",
                     "right": v == "consistent" and who == [me["author"]], "nearest": min(s, key=lambda a: s[a]["distance"])})
    return rows


def halves(texts, size):
    """Two stretches of one book as two texts. The answer 'same author' may come from the author, the subject or the typist: an upper bound."""
    out = []
    for t in texts:
        if len(t["words"]) >= 2 * size:
            who = t["author"] if not t["author"].startswith(NOBODY) else f"book {t['id']}"
            out += [t | {"words": t["words"][:size], "group": who}, t | {"words": t["words"][-size:], "group": who}]
    return out


def main(path, known, out):
    texts = load(path, known)
    prose = [t for t in texts if t["genre"] == "prose" and t["period"] == "new"]
    seen = [t for t in prose if t["seen"]]
    several = {a for a, n in Counter(t["author"] for t in seen).items() if n > 1}
    rows, summary = [], []
    say = lambda test, setup, k, n, what: summary.append(dict(zip(("test", "setup", "measure", "count", "of", "share", "low", "high"), (test, setup, what, k, n, k / n if n else None, *(wilson(k, n) if n else (None, None))))))
    with ProcessPoolExecutor(4) as pool:
        for spec in SETS:
            kind, n, top = spec
            limits = st.calibrate([st.features(t["words"], kind, n) for t in seen], [t["author"] for t in seen], n=top, metric=METRIC, seed=1)
            got = [r for x in pool.map(one, [(prose, i, spec, limits) for i, t in enumerate(prose) if not t["seen"]]) for r in x]
            rows += got
            name = f"{kind}:{n}:{top}"
            known_ = [r for r in got if r["trial"] == "author present"]
            strangers = [r for r in got if r["trial"] == "author absent"]
            say("unseen works", name, sum(r["nearest"] == r["author"] for r in known_), len(known_), "nearest author right")
            say("unseen works", name, sum(r["right"] for r in known_), len(known_), "right author named")
            say("unseen works", name, sum(bool(r["named"]) and not r["right"] for r in known_), len(known_), "wrong author named")
            say("unseen works", name, sum(bool(r["named"]) for r in strangers), len(strangers), "stranger given a name")
            print(name, "limits from", len(seen), "seen works of", len(several), "authors with several;", {k: round(v, 3) for k, v in limits.items() if v is not None and k in ("share", "near", "far", "known_named_right", "strangers_named")}, flush=True)
    both = {}
    for a, b in zip(rows[:len(rows) // 2], rows[len(rows) // 2:]):
        both[a["title"], a["trial"]] = (a, b)
    for trial, what in (("author present", "right author named"), ("author absent", "stranger given a name")):
        x = [p for (_, t), p in both.items() if t == trial]
        good = [a["named"] == b["named"] and a["named"] != "" and (a["right"] or trial == "author absent") for a, b in x]
        say("unseen works", "both sets agree", sum(good), len(good), what)
    for label, chosen in (("verse, new", [t for t in texts if t["genre"] == "verse" and t["period"] == "new"]), ("verse, middle", [t for t in texts if t["genre"] == "verse" and t["period"] == "middle"]), ("hagiography, old", [t for t in texts if t["genre"] == "hagiography"]), ("hymns, old", [t for t in texts if t["genre"] == "hymn"])):
        for size in (1000, 2000, 5000):
            h = halves(chosen, size)
            if len(h) < 8:
                continue
            for kind, n, top in SETS:
                r = st.leave_one_out([st.features(t["words"], kind, n) for t in h], [t["group"] for t in h], n=top, metric=METRIC, permutations=0)
                say(f"two stretches of each book: {label}", f"{kind}:{n}:{top}, {size} words", r["correct"], r["texts"], "nearest text is by the same author")
    # The same author in verse and in prose: only his verse is among the candidates.
    verse = [t for t in texts if t["genre"] == "verse" and t["period"] == "new"]
    poets = {t["author"] for t in verse}
    cross = [t for t in texts if t["genre"] in ("prose", "drama") and t["period"] == "new" and t["author"] in poets]
    for kind, n, top in SETS:
        hits, authors = 0, set()
        for t in cross:
            s = st.compare([st.features(v["words"], kind, n) for v in verse], [v["author"] for v in verse], st.features(t["words"], kind, n), n=top, metric=METRIC, iterations=1)
            hits += min(s, key=lambda a: s[a]["distance"]) == t["author"]
            authors.add(t["author"])
        say("prose of a poet against verse of all poets", f"{kind}:{n}:{top}, {len(poets)} poets, {len(authors)} with prose", hits, len(cross), "nearest author right")
    out.mkdir(parents=True, exist_ok=True)
    write(out / "unseen-authors-works.csv", rows)
    write(out / "unseen-authors.csv", summary)
    for s in summary:
        print(s["test"], "|", s["setup"], "|", s["measure"], s["count"], "/", s["of"], "" if s["share"] is None else f"{s['share']:.2f} ({s['low']:.2f}-{s['high']:.2f})")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
