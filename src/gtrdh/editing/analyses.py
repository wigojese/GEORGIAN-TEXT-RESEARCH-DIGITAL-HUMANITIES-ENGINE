"""The comparison of witnesses as a recorded analysis."""
from collections import Counter

from ..texts import Analysis, Output, method
from . import collate

SUBSTANCE = ("morphological", "lexical", "word_order", "absent_here", "present_here", "unclassified")
TENTHS = 10


def names_of(texts) -> list[str]:
    return [t.labels["siglum"] for t in texts]


def _collation(texts, p, seed) -> Output:
    names = names_of(texts)
    r = collate.collate({n: t.series() for n, t in zip(names, texts)})
    text = dict(zip(names, texts))

    def place(sign, reading, column):
        """The reading in the text of the witness. An absent word has a place without length, after the word before it."""
        words = text[sign].words
        if sign in reading["places"]:
            a, b = reading["places"][sign]
            return [words[a].start, words[b - 1].end]
        before = next((c[sign] for c in reversed(r["columns"][:column]) if sign in c), None)
        return [words[before].end] * 2 if before is not None else [words[0].start] * 2
    entries = [{"entry": e["entry"], "column": e["column"], "moved_to": e["moved_to"], "readings": [{"text": x["text"], "class": x["class"], "witnesses": x["witnesses"], "places": {s: place(s, x, e["column"]) for s in x["witnesses"]}} for x in e["readings"]]} for e in r["entries"]]
    same = {(a["a"], a["b"]): 0 for a in r["agreement"]}
    forms = {n: t.series() for n, t in zip(names, texts)}
    for c in r["columns"]:
        for a, b in same:
            same[a, b] += a in c and b in c and forms[a][c[a]] == forms[b][c[b]]
    pairs = [{**a, "same_spelling_share": same[a["a"], a["b"]] / a["words"] if a["words"] else None} for a in r["agreement"]]
    step = max(1, -(-r["places"] // TENTHS))
    along = [Counter() for _ in range(TENTHS)]
    for e in r["entries"]:
        for x in e["readings"][1:]:
            along[min(TENTHS - 1, e["column"] // step)][x["class"]] += 1
    out = Output({"witnesses": [{"siglum": n, "document": t.document, "title": t.title, "words": len(t.words), "from": r["coverage"][n][0], "to": r["coverage"][n][1]} for n, t in zip(names, texts)],
                  "entries": entries, "classes": [{"class": k, "readings": v} for k, v in sorted(r["classes"].items(), key=lambda x: -x[1])], "agreement": pairs, "gaps": r["gaps"],
                  "along": [{"part": i + 1, **{k: c[k] for k in collate.SPELLING + SUBSTANCE if any(a[k] for a in along)}} for i, c in enumerate(along)]},
                 {"places": r["places"], "places_with_variants": len(r["entries"]), "beyond_spelling": sum(any(x["class"] in SUBSTANCE for x in e["readings"]) for e in r["entries"])},
                 ["The comparison shows that witnesses differ. Which reading is older, or an omission, an addition or an error, is a judgement: gtrdh variant judge",
                  "Agreement of witnesses is not descent. Shared readings may be independent, or the original reading"])
    if any(t.labels.get("unregistered") for t in texts):
        out.warnings.append("Nobody has registered these texts as witnesses of one work: gtrdh witness template")
    if r["not_aligned"]:
        out.warnings.append("Stretches without common words were left without comparison: " + ", ".join(f"{a} and {b} words" for a, b in r["not_aligned"]))
    if weak := [f"{a['a']} and {a['b']}" for a in pairs if not a["words"] or a["words"] - a["places"] < 0.3 * min(len(text[a["a"]].words), len(text[a["b"]].words))]:
        out.warnings.append("Less than a third of the shorter text agrees: " + ", ".join(weak) + ". They may be different texts or redactions")
    return out


ANALYSES = (Analysis(method("collation", "Comparison of witnesses word by word", "tested", "Where do the witnesses of one text differ?", "words, places, readings, class of each difference", "the texts are witnesses of one work and divided into words by the same rules",
                                         "editions already normalize; faults of digital copies look like variants", "punctuation is not compared; the class morphological or lexical is judged by letters only; moved words are found within 40 words"),
                                  _collation, {}, needs=("witnesses",)),)
