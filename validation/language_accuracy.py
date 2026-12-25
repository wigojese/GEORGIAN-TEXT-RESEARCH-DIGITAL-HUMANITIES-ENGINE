"""Accuracy on treebank test files, with intervals. Usage: language_accuracy.py directory-with-conllu-files out-directory

Files: <language>_<treebank>-<part>.conllu from Universal Dependencies (oge_glc, oge_oglauro, oge_midglauro, ka_glc, ka_gnc).
The interval comes from drawing whole blocks of 20 neighbouring sentences again, because neighbours are from one text and are alike.
"""
import re
import sys
from pathlib import Path

import numpy as np
from known_authors import write

from gtrdh.linguistic.attested import Attested, evaluate
from gtrdh.linguistic.conllu import as_text, parse
from gtrdh.preprocessing.tokenize import sentences, tokenize

BLOCK, SAMPLES = 20, 1000
TESTS = [("Old, GLC", "oge_glc", "old", ["oge_glc"]), ("Old, OGLauRo", "oge_oglauro", "old", ["oge_glc"]), ("Middle, MidGLauRo", "oge_midglauro", "middle", ["oge_glc", "ka_gnc"]),
         ("Modern, GLC", "ka_glc", "modern", ["ka_glc"]), ("Modern, GNC", "ka_gnc", "modern", ["ka_gnc"])]


def read(folder, bank, part):
    f = folder / f"{bank}-{part}.conllu"
    return parse(f.read_text(encoding="utf-8"), join_split_words=bank == "ka_gnc") if f.exists() else []


def interval(table, score):
    """table: blocks x counts. score: from summed counts to a number."""
    rng, n = np.random.default_rng(1), len(table)
    draws = [score(table[rng.integers(0, n, n)].sum(0)) for _ in range(SAMPLES)]
    return score(table.sum(0)), *np.quantile(draws, [0.025, 0.975])


def blocks(s):
    return [s[i:i + BLOCK] for i in range(0, len(s), BLOCK)]


def f1(c):
    return 2 * c[0] / (c[1] + c[2])


def main(folder, out):
    rows = []
    for name, bank, period, sources in TESTS:
        test = read(folder, bank, "test")
        train = [s for b in sources for part in ("train", "dev") for s in read(folder, b, part)]
        model = Attested.learn(train, name="+".join(sources))
        text = lambda s: " ".join(w.form for t in s.tokens for w in t.words)
        seen = {text(s) for s in train}
        leak = sum(text(s) in seen for s in test)
        words, ends, lemma = [], [], []
        for b in blocks(test):
            body, placed = as_text(b)
            toks = tokenize(body, period)
            letters = lambda x: {s for s in x if re.search(r"\w", body[s[0]:s[1]])}
            g, f = letters({(a, e) for p in placed for _, a, e in p.tokens}), letters({(t.start, t.end) for t in toks})
            gs, fs = {(p.start, p.end) for p in placed}, set(sentences(body, toks, period))
            words.append((len(g & f), len(g), len(f)))
            ends.append((len(gs & fs), len(gs), len(fs)))
            r, h = evaluate(model, b), evaluate(model, [s for s in b if text(s) not in seen])
            lemma.append([round(r[k] * r["words"]) for k in ("lemma", "upos")] + [r["words"]] + [round((h["lemma"] or 0) * h["words"]), h["words"]])
        for what, table, score in (("words, F1", words, f1), ("sentences, F1", ends, f1), ("lemma, first reading", lemma, lambda c: c[0] / c[2]), ("part of speech, first reading", lemma, lambda c: c[1] / c[2]), ("lemma, without repeated sentences", lemma, lambda c: c[3] / c[4])):
            v, low, high = interval(np.array(table), score)
            rows.append({"test": name, "measure": what, "value": v, "low": low, "high": high, "sentences": len(test), "words": int(np.array(lemma)[:, 2].sum()), "learned_from": "+".join(sources), "test_sentences_also_in_training": leak})
            print(name, "|", what, f"{v:.3f} ({low:.3f}-{high:.3f})", "| repeated", leak, "of", len(test))
    write(out / "language-accuracy.csv", rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
