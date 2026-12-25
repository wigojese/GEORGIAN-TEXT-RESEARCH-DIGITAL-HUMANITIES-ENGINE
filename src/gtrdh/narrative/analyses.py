"""Phase 8 as recorded analyses: speech, divisions, a map of the narration, grammar. Every row leads to its place."""
import bisect
from collections import Counter

from ..runs import Refused
from ..texts import Analysis, Output, Text, method
from . import cues, divisions, speech


def between(t: Text, s: int, e: int) -> tuple[int, int]:
    """Numbers of the words from s to e."""
    starts = [w.start for w in t.words]
    return bisect.bisect_left(starts, s), bisect.bisect_left(starts, e)


def units_of(t: Text, spec: str) -> tuple[str, list[tuple[int, int, str]]]:
    """(name of the division used, [(start, end, title)]). auto: chapters if the text has them, else ten equal parts."""
    kind, _, arg = spec.strip().partition(":")
    if kind in ("chapters", "auto"):
        named = divisions.headings(t.body)
        found = divisions.chapters(t.body) if named else list(zip([0, *t.parts[1:]], [*t.parts[1:], len(t.body)])) if len(t.parts) > 1 else []
        if len(found) > 1:
            heads = dict(named)
            return "chapters", [(s, e, next((t.body[a:b].strip(" .\n") for a, b in heads.items() if s <= a < e and between(t, s, a)[1] - between(t, s, a)[0] <= 30), "") or str(i)) for i, (s, e) in enumerate(found, 1)]
        if kind == "chapters":
            raise Refused("The text has no chapter headings. Use parts:10, paragraphs, words:200 or set:ID")
        kind, arg = "parts", "10"
    if kind == "paragraphs":
        return kind, [(s, e, str(i)) for i, (s, e) in enumerate(divisions.paragraphs(t.body), 1)]
    if kind == "sentences":
        first: dict[int, list] = {}
        for w in t.words:
            first.setdefault(w.sentence, [w.start, w.end])[1] = w.end
        return kind, [(s, e, str(k + 1)) for k, (s, e) in first.items()]
    if kind == "set" and arg.isdigit():
        return spec, [(m["start"], m["end"], m["title"] or f"{i}. {m['kind']}") for i, m in enumerate(t.sets[int(arg)]["marks"], 1)]
    if kind in ("words", "parts") and arg.isdigit() and int(arg):
        n = len(t.words)
        size = int(arg) if kind == "words" else n / min(int(arg), n)
        cuts = [round(i * size) for i in range(int(-(-n // size)) + 1) if round(i * size) < n]
        return f"{kind}:{arg}", [(t.words[a].start, t.words[(b or n) - 1].end, str(i)) for i, (a, b) in enumerate(zip(cuts, [*cuts[1:], None]), 1)]
    raise Refused(f"Unknown units '{spec}'. Use chapters, paragraphs, sentences, words:200, parts:10, set:ID or auto")


def _speech(texts, p, seed) -> Output:
    rows, facts = [], Counter()
    signs, verbs, open_, words = Counter(), Counter(), 0, 0
    for t in texts:
        found = speech.find(t.body)
        spoken = set()
        for x in found:
            a, b = between(t, x.start, x.end)
            spoken.update(range(a, b))
            rows.append({"document": t.document, "start": x.start, "end": x.end, "words": b - a, "sign": x.sign, "turn": x.turn, "level": x.level, "verb": x.verb, "clause": list(x.clause) if x.clause else None, "closed": x.closed})
            signs[x.sign] += 1
            open_ += not x.closed
        verbs.update(v for v in {x.turn: x.verb for x in found}.values() if v)
        facts["words_in_speech"] += len(spoken)
        facts["turns"] += len({x.turn for x in found})
        words += len(t.words)
    out = Output({"speech": rows, "verbs": [{"verb": v, "turns": n} for v, n in verbs.most_common()]},
                 {"turns": facts["turns"], "words_in_speech": facts["words_in_speech"], "words": words, "share_of_words": facts["words_in_speech"] / words, "signs": dict(signs)}, ["Only speech with a written sign is found. Quotation marks and dashes were often added by an editor"])
    if open_:
        out.warnings.append(f"{open_} of {len(rows)} passages have an opening mark without a closing one and end with their paragraph" + (". Speeches run over several paragraphs here, so the count is too low" if open_ > len(rows) / 10 else ""))
    if not rows:
        out.warnings.append("No signs of speech were found. That does not mean that nobody speaks")
    if signs["particle"]:
        out.warnings.append("Speech found by the particle -ო is uncertain: its beginning is taken from the colon before it")
    return out


def _divisions(texts, p, seed) -> Output:
    t = texts[0]
    r = divisions.propose(t.body, count=p["count"])
    out = Output({"headings": [{"heading": t.body[s:e], "start": s} for s, e in divisions.headings(t.body)], "proposed": r["borders"]}, {"paragraphs": r["paragraphs"], "origin_of_headings": "the text", "origin_of_proposed": "the program"},
                 ["Proposed borders are a guess: on 46 works a third of them met a chapter of the author when the number of chapters was known"])
    if r["note"]:
        out.warnings.append(r["note"])
    return out


def _narrative(texts, p, seed) -> Output:
    t = texts[0]
    name, units = units_of(t, p["units"])
    found, cue = speech.find(t.body), cues.find(t.body)
    spoken = [False] * len(t.words)
    for x in found:
        a, b = between(t, x.start, x.end)
        spoken[a:b] = [True] * (b - a)
    inside = lambda c: any(x.start <= c["start"] < x.end for x in found)
    told = [c for c in cue if not inside(c)]
    rows, n = [], len(t.words)
    for s, e, title in units:
        a, b = between(t, s, e)
        if a == b:
            continue
        by_sentence = Counter(w.sentence for w in t.words[a:b])
        turns = Counter()
        for x in found:
            if s <= x.start < e and x.level == 1:
                i, j = between(t, x.start, x.end)
                turns[x.turn] += j - i
        speech_words = sum(spoken[a:b])
        counts = Counter(c["cue"] for c in told if s <= c["start"] < e)
        marks = {}
        for k, m in t.sets.items():
            if f"set:{k}" != p["units"]:
                cover = Counter()
                for x in m["marks"]:
                    i, j = between(t, max(s, x["start"]), min(e, x["end"]))
                    if j > i:
                        cover[x["kind"]] += j - i
                if cover:
                    marks[f"{k}:{m['scheme']}"] = {q: v / (b - a) for q, v in cover.items()}
        outside = b - a - speech_words
        rows.append({"title": title, "start": s, "end": e, "words": b - a, "position": a / n, "share_of_text": (b - a) / n, "speech_share": speech_words / (b - a), "turns": len(turns), "longest_turn": max(turns.values(), default=0),
                     "sentence_length": (b - a) / len(by_sentence), "narrator_words": outside, **{k: counts[k] for k in cues.CUES}, "questions": t.body[s:e].count("?"), "exclamations": t.body[s:e].count("!"), "marks": marks})
    places = [{"cue": c["cue"], "what": cues.NOTES[c["cue"]], "start": c["start"], "end": c["end"], "words": t.body[c["start"]:c["end"]]} for c in told if c["cue"] not in ("first_person", "second_person")]
    out = Output({"units": rows, "cues": places}, {"units": name, "count": len(rows), "words": n, "marks_by_people": {str(k): f"{m['scheme']}, {m['by']}" for k, m in t.sets.items()}},
                 ["Cues are places to read, not findings: a word of remembering does not prove an analepsis", "Counts of cues are for units of different length: divide by narrator_words before comparing"])
    if name.startswith(("parts", "words")):
        out.warnings.append("The units are equal pieces made by the program, not parts of the composition")
    if not t.sets:
        out.warnings.append("Levels, perspective, order and tempo need a reader: gtrdh units template")
    return out


def _grammar(texts, p, seed) -> Output:
    count, basis, doubt, words, unread, total = Counter(), {}, Counter(), 0, 0, Counter()
    for t in texts:
        for w in t.words:
            words += 1
            if w.reading is None:
                unread += 1
                continue
            upos, feats, b = w.reading
            for k in [("part of speech", upos or "?"), *((f, v) for f, v in (feats or {}).items())]:
                count[k] += 1
                total[k[0]] += 1
                basis.setdefault(k, Counter())[b] += 1
                doubt[k] += w.options > 1
    rows = [{"feature": f, "value": v, "count": n, "share_of_feature": n / total[f], "several_readings": doubt[f, v], "basis": dict(basis[f, v])} for (f, v), n in sorted(count.items(), key=lambda x: (x[0][0] != "part of speech", x[0][0], -x[1], x[0][1]))]
    out = Output({"grammar": rows}, {"words": words, "words_without_reading": unread, "words_with_several_readings": sum(w.options > 1 for t in texts for w in t.words), "checked_by_a_person": sum(bool(w.reading) and w.reading[2] == "person" for t in texts for w in t.words)})
    if unread:
        out.warnings.append(f"This is a partial analysis: {unread} of {words} words have no reading, and they are not a random sample")
    if any(t.draft for t in texts):
        out.warnings.append("The readings are a draft that no person has checked in full")
    return out


ANALYSES = (
    Analysis(method("speech", "Direct speech by its signs", "tested", "Where do characters speak, and how much?", "passages, turns, words in speech, reporting verbs", "speech is marked by quotation marks, by a dash at the start of a paragraph or by -ო",
                    "the editor's punctuation", "unmarked, indirect and free indirect speech is not found; quoted letters, verses and thoughts count as speech; who speaks is a separate question"), _speech, {}, needs=("body",)),
    Analysis(method("divisions", "Headings and proposed borders", "experimental", "Where might the text be divided?", "headings; borders between paragraphs with score and reasons", "a new part changes vocabulary, begins with the narrator, a long paragraph or a time expression",
                    "dialogue, verse, one-paragraph texts", "tested almost only on new prose; two of three proposals miss the author's chapters"), _divisions, {"count": 0}, "C_inference", ("body", "one")),
    Analysis(method("narrative", "Map of the narration", "experimental", "How do speech, pace and signs of narration change through the text?", "per unit: length, share of speech, turns, sentence length, cues outside speech, marks made by people", "the cues are used in their usual sense",
                    "punctuation, choice of units", "no narrator, level, perspective or order in time is recognised; those come from a reader's marks"), _narrative, {"units": "auto", "marks": ""}, needs=("body", "one")),
    Analysis(method("grammar", "Parts of speech and forms", "tested", "Which grammatical forms does the text use, as far as they are known?", "count by feature and value, basis of the readings, words with several readings", "the readings are right", "treebank conventions, unread words", "a draft for all periods until a person checks it; unread words are counted apart"),
             _grammar, {}, needs=("lemmas",)),
)
