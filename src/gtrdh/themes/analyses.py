"""Themes, topics, likeness and shared passages as recorded analyses."""
import bisect
from collections import Counter

import numpy as np

from ..analysis import lexical as lx
from ..characters import network
from ..narrative.analyses import units_of
from ..runs import Refused
from ..texts import Analysis, Output, method
from . import lists, reuse, topics


def _themes(texts, p, seed) -> Output:
    names = [e["name"] for e in texts[0].wordlist]
    found = [lists.occurrences(t.series(), t.wordlist) for t in texts]
    places = [{"entry": o["entry"], "document": t.document, "start": t.words[o["first"]].start, "end": t.words[o["last"]].end, "form": o["form"]} for t, os in zip(texts, found) for o in os]
    counts = [Counter(o["entry"] for o in os) for os in found]
    sizes, n = [len(t.words) for t in texts], sum(len(t.words) for t in texts)
    out = Output({"entries": [], "by_text": [], "by_part": [], "by_group": [], "together": [], "with_characters": [], "places": places}, {"list": p["list"], "words": n, "texts": len(texts)})
    parts, titles = (counts, None), None
    if len(texts) == 1:                                # one text: dispersion over its divisions
        t = texts[0]
        name, units = units_of(t, p["parts"])
        cut = [s for s, *_ in units]
        where = lambda s: max(0, bisect.bisect_right(cut, s) - 1)
        parts, sizes = [Counter() for _ in units], [0] * len(units)
        for w in t.words:
            sizes[where(w.start)] += 1
        for o in places:
            parts[where(o["start"])][o["entry"]] += 1
        titles = [x for *_, x in units]
        out.facts["parts"] = {"units": name, "titles": titles, "words": sizes}
        out.tables["by_part"] = [{"entry": e, "counts": [c[e] for c in parts], "per_10k": [lx.per_10k(c[e], s) if s else 0.0 for c, s in zip(parts, sizes)]} for e in names]
    else:
        parts = counts
        out.tables["by_text"] = [{"document": t.document, "title": t.title, "entry": e, "count": c[e], "per_10k": lx.per_10k(c[e], len(t.words))} for t, c in zip(texts, counts) if t.words for e in names]
        groups = list(dict.fromkeys(str(t.labels.get(p["label"]) or t.stage) for t in texts))
        rng = np.random.default_rng(seed)
        for g in groups:
            rows = [i for i, t in enumerate(texts) if str(t.labels.get(p["label"]) or t.stage) == g and t.words]
            for e in names:
                rate = np.array([lx.per_10k(counts[i][e], len(texts[i].words)) for i in rows])
                boot = rate[rng.integers(0, len(rate), (1000, len(rate)))].mean(1) if len(rate) > 1 else None
                out.tables["by_group"].append({"group": g, "entry": e, "texts": len(rows), "texts_with_it": int((rate > 0).sum()), "median_per_10k": float(np.median(rate)), "mean_per_10k": float(rate.mean()),
                                               "mean_low": float(np.quantile(boot, 0.025)) if boot is not None else None, "mean_high": float(np.quantile(boot, 0.975)) if boot is not None else None})
    total = sum(counts, Counter())
    for e in texts[0].wordlist:
        forms = Counter(o["form"] for o in places if o["entry"] == e["name"])
        d = lx.dispersion([c[e["name"]] for c in parts], sizes)
        out.tables["entries"].append({"entry": e["name"], "kind": e["kind"], "count": total[e["name"]], "per_10k": lx.per_10k(total[e["name"]], n), "parts_with_it": d["range"], "dp_norm": d["dp_norm"], "different_forms": len(forms), "forms": dict(forms.most_common(12)),
                                      **({k: e[k] for k in ("at", "uncertainty", "source")} if e.get("at") else {})})
    # Together: stretches of all texts in a row. Chance slides one entry along the row, which keeps its clusters.
    sets, cast = [], []
    for t, os in zip(texts, found):
        _, units = units_of(t, p["together"])
        starts, mine = [s for s, *_ in units], [set() for _ in units]
        for o in os:
            mine[max(0, bisect.bisect_right(starts, t.words[o["first"]].start) - 1)].add(o["entry"])
        sets += mine
        if p["characters"]:
            cast = [set(x) for x in mine]
            for m in t.mentions:
                if m["person"]:
                    cast[max(0, bisect.bisect_right(starts, m["start"]) - 1)].add(("person", m["person"]))
    out.tables["together"] = network.pairs(sets) if len(sets) > 1 else []
    if cast:
        people = Counter(x for u in cast for x in u if isinstance(x, tuple))
        keep = [{x for x in u if not isinstance(x, tuple) or people[x] >= 5} for u in cast]
        cell = lambda x: x if isinstance(x, tuple) else ("entry", x)
        rows = network.pairs([{cell(x) for x in u} for u in keep])
        out.tables["with_characters"] = [{"entry": r["pair"][0][1], "character": r["pair"][1][1], **{k: r[k] for k in ("together", "expected", "p")}} for r in rows if r["pair"][0][0] == "entry" and r["pair"][1][0] == "person"]
    out.warnings = ["A word of the list is a trace, not the theme itself: read the places. A theme can be present without any of these words"]
    if silent := [e for e in names if not total[e]]:
        out.warnings.append(f"Not found at all: {', '.join(silent)}. Check the list before you conclude anything")
    if out.tables["together"] or out.tables["with_characters"]:
        out.warnings.append("The p-values are not corrected for the number of pairs: with 20 pairs one falls under 0.05 by chance")
    if len({t.stage for t in texts}) > 1:
        out.warnings.append("The texts are of different periods. The same word may have meant something else, and genres differ between periods")
    return out


def _topics(texts, p, seed) -> Output:
    if p["model"] not in topics.MODELS:
        raise Refused(f"Unknown model '{p['model']}'. Use one of: {', '.join(topics.MODELS)}")
    try:
        r = topics.fit([t.series(p["unit"]) for t in texts], [t.labels.get("author") for t in texts], model=p["model"], topics=p["topics"], chunk=p["stretch"], stem=p["letters"], frequent=p["frequent"], min_texts=p["min_texts"], resamples=p["resamples"], seed=seed)
    except ValueError as e:
        raise Refused(str(e)) from e
    rows, groups = [], list(dict.fromkeys(str(t.labels.get(p["label"]) or t.stage) for t in texts))
    out = Output({"topics": rows, "by_text": [], "by_group": [], "stretches": []}, {"chance_coherence": r["chance_coherence"], "stretches": r["stretches"], "usable_words": r["usable_words"], "model": p["model"]})
    for t in r["topics"]:
        sound = t["coherence"] > max(2 * r["chance_coherence"], 0.1) and (t["stability"] or 0) >= 0.6
        rows.append({"topic": t["topic"], "words": [w["word"] for w in t["words"]], "share": t["share"], "coherence": t["coherence"], "stability": t["stability"], "largest_author": t["largest_author"], "largest_author_share": t["largest_author_share"],
                     "remark": "one author" if t["one_author"] else "holds" if sound else "weak"})
        out.tables["by_text"] += [{"topic": t["topic"], "document": x.document, "title": x.title, "share": v} for x, v in zip(texts, t["by_text"])]
        out.tables["by_group"] += [{"topic": t["topic"], "group": g, "mean_share": float(np.mean([v for x, v in zip(texts, t["by_text"]) if str(x.labels.get(p["label"]) or x.stage) == g]))} for g in groups]
        if p["unit"] == "form":
            out.tables["stretches"] += [{"topic": t["topic"], "document": texts[s["text"]].document, "start": texts[s["text"]].words[s["first"]].start, "end": texts[s["text"]].words[s["last"] - 1].end, "share": s["share"]} for s in t["stretches"]]
    weak = sum(x["remark"] != "holds" for x in rows)
    out.warnings = ["A topic is a list of words that stand near each other, not a theme. Give it a name only after reading its stretches; the name is an interpretation",
                    f"{weak} of {len(rows)} topics are weak or belong mostly to one author", "Another number of topics gives other topics. Try several and keep what returns"]
    if len({t.stage for t in texts}) > 1:
        out.warnings.append("Texts of different periods in one model: a topic may show the spelling of a century")
    return out


def _likeness(texts, p, seed) -> Output:
    if len(texts) < 2:
        raise Refused("At least two texts are needed")
    try:
        r = topics.likeness([t.series(p["unit"]) for t in texts], chunk=p["stretch"], stem=p["letters"], frequent=p["frequent"], top=p["limit"], seed=seed)
    except ValueError as e:
        raise Refused(str(e)) from e
    place = lambda t, w: {"start": t.words[w[0]].start, "end": t.words[w[1] - 1].end} if p["unit"] == "form" else {"start": None, "end": None}
    pairs = []
    for x in r["pairs"]:
        a, b = texts[x["a"]], texts[x["b"]]
        pairs.append({"document": a.document, **place(a, x["a_words"]), "other_document": b.document, **{f"other_{k}": v for k, v in place(b, x["b_words"]).items()}, "likeness": x["likeness"], "shared_words": x["shared_words"]})
    rows = [{"document": texts[i].document, "title": texts[i].title, "other_document": texts[j].document, "other_title": texts[j].title, "likeness": r["texts"][i][j]} for i in range(len(texts)) for j in range(i + 1, len(texts))]
    return Output({"pairs": pairs, "texts": sorted(rows, key=lambda x: (-x["likeness"], x["document"], x["other_document"]))}, {"stretches": r["stretches"], "usual": r["usual"], "top_hundredth": r["top_hundredth"]},
                  ["Likeness of vocabulary is not likeness of meaning, and neither shows that one text knew the other", "Period, genre and names raise it. Compare with the usual value of these texts"])


def _reuse(texts, p, seed) -> Output:
    if len(texts) < 2:
        raise Refused("At least two texts are needed")
    if p["about"] and p["about"] not in {t.document for t in texts}:
        raise Refused(f"Document {p['about']} is not among these texts")
    r = reuse.find([t.series() for t in texts], shortest=p["shortest"], frequent=p["frequent"], seed=seed)
    rows = []
    for x in r["pairs"]:
        a, b = texts[x["a"]], texts[x["b"]]
        if p["about"] and p["about"] not in (a.document, b.document):
            continue
        author = a.labels.get("author")
        same = bool(author) and author == b.labels.get("author") and not str(author).startswith("უცნობი")
        if p["other_authors_only"] and same:
            continue
        rows.append({"document": a.document, "start": a.words[x["a_span"][0]].start, "end": a.words[x["a_span"][1] - 1].end, "other_document": b.document, "other_start": b.words[x["b_span"][0]].start, "other_end": b.words[x["b_span"][1] - 1].end,
                     "class": x["class"], "shared_words": x["shared"], "score": x["score"], "same_spelling": x["same_spelling"], "texts_with_it": x["texts_with_it"], "same_author": same})
    title, pairs = {t.document: t.title for t in texts}, {}
    for x in rows:
        q = pairs.setdefault((x["document"], x["other_document"]), {"document": x["document"], "title": title[x["document"]], "other_document": x["other_document"], "other_title": title[x["other_document"]], "passages": 0, "shared_words": 0, "longest": 0, "classes": Counter()})
        q["passages"] += 1
        q["shared_words"] += x["shared_words"]
        q["longest"] = max(q["longest"], x["shared_words"])
        q["classes"][x["class"]] += 1
    out = Output({"passages": rows[:p["limit"]], "texts": sorted(({**q, "classes": dict(q["classes"])} for q in pairs.values()), key=lambda q: (-q["shared_words"], q["document"], q["other_document"]))},
                 {"passages": len(rows), "limit_of_score": r["limit"], "as_good_in_shuffled_texts": r["by_chance"], "found_in_all": len(r["pairs"]), "classes": dict(Counter(x["class"] for x in rows))},
                 ["The classes describe how alike the wording is. They do not say who took from whom: a third source, the Bible or a set phrase of the genre explains many pairs",
                  "Free retelling, translation and a shared motif without shared words are not found"])
    if len(rows) > p["limit"]:
        out.warnings.append(f"{len(rows) - p['limit']} weaker passages are not listed. Raise limit to see them")
    return out


ANALYSES = (
    Analysis(method("themes", "Themes and motifs by a list of words", "tested", "Where and how often do the words of this list occur?", "places, frequency per 10,000 words, dispersion, joint occurrence", "the words mean on the list what they mean in the text",
                    "genre, topic, change of meaning, length", "finds words, not ideas; metaphor and irony are not told apart"), _themes, {"list": 0, "parts": "auto", "together": "words:100", "label": "period", "characters": False, "cast": 0}, needs=("body", "list")),
    Analysis(method("topics", "Topics: words that stand near each other", "experimental", "Which groups of words return together?", "words of each topic, share, coherence against chance, stability under resampling, share of one author", "a stretch of text has few subjects",
                    "author, work, period, spelling, names", "names nothing; depends on the number of topics and on the preparation; rich Georgian forms are cut to their first letters"), _topics,
             {"model": "nmf", "topics": 12, "stretch": 500, "unit": "form", "letters": 5, "frequent": 150, "min_texts": 3, "resamples": 5, "label": "period"}, "C_inference"),
    Analysis(method("likeness", "Stretches with like vocabulary", "experimental", "Which parts of different texts use the most similar words?", "cosine of weighted word counts", "shared rare words point to a shared subject", "names, period, genre", "vocabulary only; not meaning, not borrowing"),
             _likeness, {"stretch": 300, "unit": "form", "letters": 5, "frequent": 150, "limit": 100}, "C_inference"),
    Analysis(method("reuse", "Passages shared by two texts", "tested", "Which passages have the same words in the same order?", "shared words, rarity score, spelling, number of texts with the passage", "shared rare words in the same order are no accident", "set phrases, the Bible, a common source",
                    "no paraphrase in other words, no translation; short quotations of common words are missed", version="2"), _reuse, {"about": 0, "other_authors_only": False, "shortest": 4, "frequent": 150, "limit": 2000}),
)
