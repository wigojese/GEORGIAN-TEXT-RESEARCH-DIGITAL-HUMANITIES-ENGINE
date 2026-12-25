"""Phase 9 as recorded analyses. Persons come from a register that a person wrote; the program finds the places."""
import bisect
import re
from collections import Counter

import numpy as np
from scipy.stats import spearmanr

from ..analysis.lexical import dispersion, per_10k
from ..narrative import speech
from ..narrative.analyses import between, units_of
from ..runs import Refused
from ..texts import Analysis, Output, method
from . import names, network

NOW = re.compile(r"(?:ბს|ბდა|ოდა|იდა|ბა|ხდა|ის)$")      # present and imperfect: the acting person stands in the nominative
NO_PRONOUNS = "Only names and titles of the register are found. Persons meant by a pronoun or left out of the sentence are not, so counts are too low, and unequally so"


def _names(texts, p, seed) -> Output:
    subject = next((t for t in texts if t.role == "disputed"), texts[0])
    others = [t for t in texts if t is not subject]
    if not others and len(texts) != 1:
        raise Refused("Give one text")
    known = Counter(w.form for t in others for w in t.words) if others else None
    rows = names.candidates([w.form for w in subject.words], known, least=p["min_count"], limit=p["limit"])
    first = {}
    for w in subject.words:
        first.setdefault(w.form, w.start)
    for r in rows:
        r["first"] = min(first[f] for f in r["forms"])
    out = Output({"candidates": rows}, {"document": subject.document, "words": len(subject.words), "comparison_texts": len(others), "comparison_words": sum(known.values()) if known else 0},
                 ["A list to choose from: it holds ordinary words, peoples and places too, and misses persons who never stand in the ergative"])
    if not others:
        out.warnings.append("Without a comparison corpus the order rests on case endings and verbs of speech only")
    return out


def speakers(t) -> list[dict]:
    """Turns with the persons named in the reporting clause. Ergative speaks in the aorist, nominative in the present and imperfect; the dative is spoken to."""
    turns: dict[int, dict] = {}
    for x in speech.find(t.body):
        a, b = between(t, x.start, x.end)
        d = turns.setdefault(x.turn, {"start": x.start, "words": 0, "speaker": None, "listener": None, "verb": x.verb, "level": x.level})
        d["words"] += b - a
        if x.clause and d["speaker"] is None:
            here = [m for m in t.mentions if x.clause[0] <= m["start"] < x.clause[1] and m["person"]]
            old = t.stage in ("old", "middle")         # there a name may act in the aorist without an ending
            acts = {m["person"] for m in here if m["case"] == "erg"} or {m["person"] for m in here if m["case"] == "bare" or (m["case"] == "nom" and (old or NOW.search(x.verb or "")))}
            told = {m["person"] for m in here if m["case"] in ("dat", "dat/gen")} - acts
            d["speaker"] = acts.pop() if len(acts) == 1 else None
            d["listener"] = told.pop() if len(told) == 1 else None
    return list(turns.values())


def _characters(texts, p, seed) -> Output:
    t = texts[0]
    name, units = units_of(t, p["units"])
    starts = [s for s, _, _ in units]
    sizes = [max(1, len(range(*between(t, s, e)))) for s, e, _ in units]
    said, rows, clear = speakers(t), [], [m for m in t.mentions if m["person"]]
    for who in sorted({m["person"] for m in clear}):
        own = [m for m in clear if m["person"] == who]
        by = [0] * len(units)
        for m in own:
            by[max(0, bisect.bisect_right(starts, m["start"]) - 1)] += 1
        mine = [x for x in said if x["speaker"] == who]
        d = dispersion(by, sizes)
        rows.append({"character": who, "mentions": len(own), "per_10k": per_10k(len(own), len(t.words)), "first": own[0]["start"], "last": own[-1]["start"], "units_with": sum(b > 0 for b in by), "dp_norm": d["dp_norm"], "acting": sum(m["case"] == "erg" for m in own),
                     "turns": len(mine), "words_spoken": sum(x["words"] for x in mine), "spoken_to": sum(x["listener"] == who for x in said), "forms": dict(Counter(m["form"] for m in own).most_common()), "by_unit": by})
    talk = Counter((x["speaker"], x["listener"]) for x in said if x["speaker"] and x["listener"])
    open_, silent = [m for m in t.mentions if not m["person"]], sum(x["speaker"] is None for x in said)
    out = Output({"characters": sorted(rows, key=lambda r: (-r["mentions"], r["character"])), "talk": [{"from": a, "to": b, "turns": n, "places": [x["start"] for x in said if (x["speaker"], x["listener"]) == (a, b)]} for (a, b), n in sorted(talk.items(), key=lambda x: (-x[1], x[0]))],
                  "open": [{"form": f, "may_be": c.split(" / "), "count": n} for (f, c), n in Counter((m["form"], " / ".join(m["candidates"])) for m in open_).most_common()]},
                 {"units": name, "unit_titles": [x for *_, x in units], "register_run": p["cast"], "turns": len(said), "turns_without_speaker": silent, "open_mentions": len(open_)},
                 [NO_PRONOUNS + ". A pronoun was not resolved because no tested tool for Georgian was found", "The number of mentions is not importance or power"])
    if said and silent:
        out.warnings.append(f"The speaker is named beside {len(said) - silent} of {len(said)} turns. The others are not given to anybody")
    return out


def _kinship(texts, p, seed) -> Output:
    t, rows = texts[0], []
    kin = {k: names.pattern(k) for k in names.KIN - {"და"}}                # და is above all "and"
    index = {w.start: i for i, w in enumerate(t.words)}
    ends = {index[m["start"]]: m for m in t.mentions if m["start"] in index}
    last = {}
    for i, m in ends.items():
        last[between(t, m["start"], m["end"])[1] - 1] = m
    sentence = lambda i, j: 0 <= j < len(t.words) and t.words[i].sentence == t.words[j].sentence
    for i, w in enumerate(t.words):
        word = next((k for k, f in kin.items() if w.form[:2] == k[:2] and f(w.form)), None)
        if not word:
            continue
        before, after = last.get(i - 1), ends.get(i + 1)
        if before and sentence(i, i - 1) and before["case"] in ("gen", "dat/gen"):
            owner, near = before, [last.get(index[before["start"]] - 1), after]
        elif after and sentence(i, i + 1) and after["case"] == "gen" and t.body[after["start"]:after["end"]].endswith(("ისი", "ისა", "სი")):
            owner, near = after, [before]
        else:
            continue
        other = next((m for m in near if m and m["person"] != owner["person"] and m["case"] not in ("gen", "dat/gen") and sentence(i, index[m["start"]])), None)
        places = [w.start, w.end, owner["start"], owner["end"], *((other["start"], other["end"]) if other else ())]
        rows.append({"person": owner["person"] or owner["candidates"], "word": word, "other": (other["person"] or other["candidates"]) if other else None, "start": min(places), "end": max(places)})
    return Output({"proposed": rows}, {"register_run": p["cast"], "found": len(rows)}, ["Read every passage before it goes into the register: a name beside a kinship word may belong to another clause"])


def _network(texts, p, seed) -> Output:
    t = texts[0]
    clear = [m for m in t.mentions if m["person"]]
    count = Counter(m["person"] for m in clear)
    keep = {k for k, n in count.items() if n >= p["min_mentions"]}
    if len(keep) < 2:
        raise Refused(f"Fewer than two characters have {p['min_mentions']} mentions. Lower min_mentions or complete the register")
    out, ranks = Output(facts={"register_run": p["cast"], "characters": len(keep), "left_out": sorted(set(count) - keep), "open_mentions": len(t.mentions) - len(clear)}), []
    out.tables = {"pairs": [], "characters": [], "groups": [], "over_time": []}
    slices_name, slices = units_of(t, p["slices"])
    for k, spec in enumerate(x for x in p["together"].split(",") if x.strip()):
        name, units = units_of(t, spec)
        starts, sets = [s for s, *_ in units], [set() for _ in units]
        for m in clear:
            i = bisect.bisect_right(starts, m["start"]) - 1
            if m["person"] in keep and i >= 0 and m["start"] < units[i][1]:
                sets[i].add(m["person"])
        pairs = network.pairs(sets)
        out.tables["pairs"] += [{"unit": name, **r} for r in pairs]
        m = network.measures(sets, resamples=p["resamples"], seed=seed)
        out.tables["characters"] += [{"unit": name, **r, "mentions": count[r["character"]]} for r in m["characters"]]
        ranks.append({r["character"]: r["strength"] for r in m["characters"]})
        g = network.groups(sets, seed=seed)
        out.tables["groups"].append({"unit": name, "units": len(units), "ties": len(pairs), "density": m["density"], "separate_parts": m["parts"], **g})
        if k == 0:                                     # change over the text, for the first definition
            cut = [s for s, *_ in slices]
            for r in pairs:
                by = [0] * len(slices)
                for s, u in zip(starts, sets):
                    by[max(0, bisect.bisect_right(cut, s) - 1)] += set(r["pair"]) <= u
                out.tables["over_time"].append({"pair": r["pair"], "by_slice": by})
    out.facts["slices"] = {"units": slices_name, "titles": [x for *_, x in slices]}
    if len(ranks) > 1 and len(keep) > 2:
        order = sorted(keep)
        a, b = ([r.get(x, 0) for x in order] for r in ranks[:2])
        rho = spearmanr(a, b).statistic if len(set(a)) > 1 and len(set(b)) > 1 else np.nan
        out.facts["order_agreement"] = None if np.isnan(rho) else float(rho)
    out.warnings = ["Standing in one unit is not friendship, talk or alliance. Kinds of relations come only from the register, with a passage", NO_PRONOUNS]
    if len(keep) < 15:
        out.warnings.append(f"With {len(keep)} characters a table says more than a graph or a measure")
    if len(ranks) < 2:
        out.warnings.append("Only one definition of 'together' was used. Try a second: the picture may depend on it")
    if any(g["random_at_least"] is not None and g["random_at_least"] > 0.05 for g in out.tables["groups"]):
        out.warnings.append("The groups are no clearer than when everybody's places are slid along the text at random: do not interpret them")
    return out


ANALYSES = (
    Analysis(method("names", "Candidates for names", "experimental", "Which words may be names of persons?", "count, uses in the ergative, nearness to verbs of speech, rarity in other texts", "persons act, and names are rare elsewhere", "a small or unlike comparison corpus; rare common words",
                    "no kind of name is told apart (person, people, place); a person chooses"), _names, {"min_count": 2, "limit": 80}, "C_inference"),
    Analysis(method("characters", "Characters through the text", "experimental", "Where does each character appear, act and speak?", "mentions, first and last place, spread, uses in the ergative, turns and words spoken, persons spoken to", "the register is right and complete",
                    "authors name some persons and mean others by pronouns", "pronouns and omitted subjects are not resolved; a speaker is known only if named in the reporting clause"), _characters, {"cast": 0, "units": "auto"}, needs=("body", "one", "cast")),
    Analysis(method("kinship", "Kinship words beside names", "experimental", "Which passages may state a family relation?", "genitive of a name beside a kinship word", "the words belong together", "free word order", "finds only the plainest wording"), _kinship, {"cast": 0}, "C_inference", ("body", "one", "cast")),
    Analysis(method("network", "Who appears together", "experimental", "Which characters stand in the same units, and does it exceed chance?", "joint units, expected number, share of shifts along the text with as many, degree, strength, betweenness, rank under resampling, groups", "a unit is a meaningful frame of being together",
                    "length of units, frequent names, unresolved pronouns", "says nothing about the kind of relation; units near each other are not independent, so the resampling is optimistic"), _network,
             {"cast": 0, "together": "paragraphs,words:100", "slices": "auto", "min_mentions": 3, "resamples": 200}, needs=("body", "one", "cast")),
)
