"""How many proper names of a treebank does the list of candidates hold?

Usage: names_in_treebanks.py words.json treebank.conllu ...     (words.json: how often each word occurs in other texts)
"""
import json
import sys
from collections import Counter
from pathlib import Path

from gtrdh.characters.names import candidates
from gtrdh.linguistic.conllu import parse

known = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
print("file,words,names_3_times_or_more,of_these_found,candidates,candidates_that_are_names,names_among_first_30")
for file in sys.argv[2:]:
    tokens = [t for s in parse(Path(file).read_text(encoding="utf-8"), join_split_words="oge" in file) for t in s.tokens]
    count, forms = Counter(), {}
    for t in tokens:
        if t.words[0].upos == "PROPN":
            count[t.words[0].lemma] += 1
            forms.setdefault(t.words[0].lemma, set()).add(t.form)
    often, every = [k for k, n in count.items() if n >= 3], set().union(*forms.values())
    rows = candidates([t.form for t in tokens], known, limit=10 ** 6)
    good = [not every.isdisjoint(r["forms"]) for r in rows]
    print(Path(file).name, len(tokens), len(often), sum(any(not forms[k].isdisjoint(r["forms"]) for r in rows) for k in often), len(rows), sum(good), sum(good[:30]), sep=",")
