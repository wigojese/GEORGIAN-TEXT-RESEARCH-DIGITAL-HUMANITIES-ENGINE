"""A visual story of one work: a page to scroll through, drawn from stored runs.

The sheet names the runs and holds the words of the author of the story. Numbers in these words are written as {names}
and filled from the runs; a name that no run gives is refused. The page is one file and loads nothing from outside.
"""
import base64
import bisect
import json
import re
from collections import Counter
from html import escape
from itertools import accumulate
from pathlib import Path

import yaml

from .. import labels, study
from ..analysis import verse
from ..charts import num
from ..runs import Refused

HERE = Path(__file__).parent
KINDS = {"verse": ("verse",), "voices": ("speech", "narrative")}            # runs that each kind of story cannot do without
SCENES = {"verse": ("order", "kinds", "borders", "rhyme", "names", "only", "words", "skin"), "voices": ("all", "chapter", "names", "words", "sentences")}
OPENING = 90                                                                # letters of a stanza or paragraph shown when it is chosen

TEMPLATES = {
    "verse": """# Visual story of a poem. Numbers are written as {names}; the program fills them from the runs.
kind: verse
document: 0
runs: {verse: 0, characters: 0, themes: 0}      # characters and themes may be left out
title: ''
lead: 'სულ {stanzas} სტროფი: {high} მაღალი და {low} დაბალი შაირით.'
examples: {low: 1, high: 2}                      # numbers of two stanzas whose first lines show the rhythm
steps:
  - {scene: order, title: '', text: ''}
  - {scene: kinds, title: '', text: 'სტროფების {one_kind}% ერთ სახეს იცავს. შემთხვევით ეს {by_chance}% იქნებოდა.'}
  - {scene: borders, title: '', text: ''}               # {high:border:4} is the share of lines with a word border after the fourth syllable
  - {scene: rhyme, title: '', text: ''}
  - {scene: names, show: [], title: '', text: ''}     # {name:X}, {name:X:high} and {name:X:low} are stanzas and shares in per cent
  - {scene: only, show: [], title: '', text: ''}      # one character among all stanzas
  - {scene: words, show: [], title: '', text: ''}     # entries of the list, others under against: []; {word:X+Y} counts stanzas with X or Y
  - {scene: skin, title: '', text: ''}
limits: ''
""",
    "voices": """# Visual story of a prose work. Numbers are written as {names}; the program fills them from the runs.
kind: voices
document: 0
runs: {speech: 0, narrative: 0, characters: 0, themes: 0}   # characters and themes may be left out
title: ''
lead: '{words} სიტყვა, {turns} რეპლიკა.'
steps:
  - {scene: 'chapter:1', title: '', text: '{chapter:1:words} სიტყვა, მეტყველება {chapter:1:speech}%'}   # also turns, questions, exclamations, sentence, longest
  - {scene: sentences, at: 1, title: '', text: ''}    # at: the chapter beside which the note stands; without it, the chapter of the note before
  - {scene: names, show: [], title: '', text: ''}     # {name:X}, {name:X:2} in chapter 2
  - {scene: words, show: [], title: '', text: ''}     # {word:X}, {word:X:2} in chapter 2
  - {scene: all, title: '', text: ''}
limits: ''
"""}


def read(path) -> dict:
    sheet = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(sheet, dict):
        raise Refused("The sheet of a story is empty. Begin with: gtrdh story template verse")
    return sheet


def _runs(conn, sheet):
    out = {}
    for name, n in (sheet.get("runs") or {}).items():
        if not n:
            continue
        r = study.show_run(conn, n)
        if r["method"] != name or r["status"] != "succeeded":
            raise Refused(f"Run {n} is not a finished analysis of the kind '{name}'")
        row = conn.execute("SELECT v.document_id, i.representation_id FROM run_input i JOIN representation p ON p.id=i.representation_id JOIN document_version v ON v.id=p.document_version_id WHERE i.run_id=%s", (n,)).fetchall()
        if [x[0] for x in row] != [sheet["document"]]:
            raise Refused(f"Run {n} does not read document {sheet['document']} alone")
        out[name] = {**r, "representation": row[0][1]}
    if lacking := [x for x in KINDS[sheet["kind"]] if x not in out]:
        raise Refused(f"This kind of story needs runs of: {', '.join(lacking)}")
    if len({r["representation"] for r in out.values()}) > 1:
        raise Refused("The runs read different layers of the text. Repeat them on one layer")
    return out


def _share(a, b) -> float:
    return 100 * a / b if b else 0.0


def _mentions(conn, runs):
    """(names in the order of their frequency, [(place, name)])"""
    if "characters" not in runs:
        return [], []
    r = runs["characters"]["results"]
    names = [x["character"] for x in r["characters"]]
    return names, conn.execute("SELECT m.start_pos, e.preferred_label FROM mention m JOIN entity e ON e.id=m.entity_id WHERE m.run_id=%s ORDER BY 1", (r["facts"]["register_run"],)).fetchall()


def _entries(runs):
    """(entries of the list of words, [(place, entry)])"""
    if "themes" not in runs:
        return [], []
    r = runs["themes"]["results"]
    return [x["entry"] for x in r["entries"]], [(x["start"], x["entry"]) for x in r["places"]]


def _weave(line) -> str:
    """Syllables of each word of a line, one digit for a word. A word without a vowel (მწდე, რბლ) has no syllable of its own."""
    return "".join(str(min(9, n)) for w in verse.WORD.findall(line) if (n := verse.syllables(w)))


def _verse(conn, sheet, runs, body, limit):
    r = runs["verse"]["results"]
    names, places = _mentions(conn, runs)
    entries, marks = _entries(runs)
    heads = [a for a, b in verse.headings(body)]
    lines = {s[0][0]: [body[a:b] for a, b in s] for s in verse.stanzas(body)}
    seen, out, doubled = set(), [], 0
    for s in r["stanzas"]:
        words = "".join(re.findall("[ა-ჿ]", body[s["start"]:s["end"]]))
        if words in seen:
            doubled += 1                           # the file holds this stanza twice
            continue
        seen.add(words)
        inside = lambda found, order: sorted({order.index(n) for a, n in found if s["start"] <= a < s["end"]})
        before = body[:s["start"]].rstrip().rsplit("\n", 1)[-1].strip(" .")
        first = body[s["start"]:s["end"]].split("\n", 1)[0].strip()
        out.append({"k": s["kind"], "n": int(before) if before.isdigit() else None, "r": s["rhyme"], "rs": s["rhyme_syllables"], "line": first[:limit], "w": [_weave(x) for x in lines[s["start"]]], "chapter": bisect.bisect_right(heads, s["start"]) - 1,
                    "who": inside(places, names), "what": inside(marks, entries), "at": s["start"]})
    kinds = {k: [x for x in out if x["k"] == k] for k in ("high", "low", "mixed", "other")}
    v = {"stanzas": len(out), "lines": r["facts"]["lines"], "doubled": doubled, "one_kind": 100 * r["facts"]["one_kind"], "by_chance": 100 * r["facts"]["by_chance"], "rhymes": len({x["r"] for x in out if x["r"]}),
         **{k: len(x) for k, x in kinds.items()}, "exceptions": len(kinds["mixed"]) + len(kinds["other"])}
    for k in ("high", "low"):
        for n in range(1, 7):
            v[f"{k}:rhyme:{n}"] = _share(sum(x["rs"] == n for x in kinds[k]), len(kinds[k]))
        v[f"{k}:share"] = _share(len(kinds[k]), len(out))
        woven = [[int(c) for c in w] for x in kinds[k] for w in x["w"]]
        v[f"{k}:lines"] = len(woven)
        v[f"{k}:odd"] = _share(sum(c for w in woven for c in w if c % 2), sum(map(sum, woven)))
        ends = Counter(n for w in woven for n in set(accumulate(w)))
        v.update({f"{k}:border:{n}": _share(ends[n], len(woven)) for n in range(1, 17)})
    v["lines_once"] = sum(len(x["w"]) for x in out)
    for i, n in enumerate(names):
        v[f"name:{n}"] = sum(i in x["who"] for x in out)
        for k in ("high", "low"):
            v[f"name:{n}:{k}"] = _share(sum(i in x["who"] for x in kinds[k]), len(kinds[k]))

    def words_of(key):
        chosen = key.split("+")
        if not set(chosen) <= set(entries):
            return None
        return sum(any(entries[i] in chosen for i in x["what"]) for x in out)
    samples = {}
    for k, n in (sheet.get("examples") or {}).items():
        x = next((x for x in out if x["n"] == n or (x["n"] is None and out.index(x) + 1 == n)), None)
        if x is None:
            raise Refused(f"There is no stanza {n}")
        samples[k] = {"n": n, "line": x["line"], "kind": x["k"]}
    return {"stanzas": out, "doubled": doubled, "names": names, "entries": entries, "chapters": [" ".join(body[a:b].split()) for a, b in verse.headings(body)], "examples": samples}, v, words_of


def _voices(conn, sheet, runs, body, limit):
    units, speech = runs["narrative"]["results"]["units"], runs["speech"]["results"]["speech"]
    tokens = conn.execute("SELECT start_pos, end_pos, form FROM token WHERE tokenization_id=%s AND kind='word' ORDER BY ord", (runs["speech"]["parameters"]["targets"][0][0],)).fetchall()
    words = [t[0] for t in tokens]
    at = lambda place: bisect.bisect_left(words, place)
    names, places = _mentions(conn, runs)
    entries, marks = _entries(runs)
    chapters = [{"title": str(u["title"]), "from": at(u["start"]), "to": at(u["end"])} for u in units]
    sentences = [(at(a), at(b)) for a, b in conn.execute("SELECT min(start_pos), max(end_pos) FROM token WHERE tokenization_id=%s GROUP BY sentence_id ORDER BY 1", (runs["speech"]["parameters"]["targets"][0][0],))]
    paragraphs, spoken = [], {i for x in speech if x["level"] == 1 for i in range(at(x["start"]), at(x["start"]) + x["words"])}
    for m in re.finditer(r"[^\n]+", body):
        a, b = at(m.start()), at(m.end())
        if b > a:
            start = m.start() + len(m[0]) - len(m[0].lstrip())
            text = body[start:m.end()].rstrip()[:limit]
            whole = [t for t in tokens[a:b] if t[1] <= start + len(text)]       # a word cut in two stays a bar
            talk = any(i in spoken for i in range(a, b))
            paragraphs.append([a, b, text, [[t[0] - start, t[1] - start] for t in whole] if talk else []])
    v = {"words": len(words), "turns": len({x["turn"] for x in speech}), "speech": _share(sum(x["words"] for x in speech if x["level"] == 1), len(words)), "chapters": len(chapters)}
    for i, u in enumerate(units, 1):
        v.update({f"chapter:{i}:words": u["words"], f"chapter:{i}:speech": 100 * u["speech_share"], f"chapter:{i}:sentence": u["sentence_length"], f"chapter:{i}:longest": u["longest_turn"], **{f"chapter:{i}:{k}": u[k] for k in ("turns", "questions", "exclamations")}})
    form = lambda i: tokens[i][2] if len(tokens[i][2]) <= limit else ""
    told, marked = [(at(p), n) for p, n in places], [(at(p), n) for p, n in marks]
    for sign, order, found in (("name", names, told), ("word", entries, marked)):
        for n in order:
            v[f"{sign}:{n}"] = sum(x == n for _, x in found)
            for i, c in enumerate(chapters, 1):
                v[f"{sign}:{n}:{i}"] = sum(x == n and c["from"] <= p < c["to"] for p, x in found)
    return {"words": len(words), "chapters": chapters, "names": names, "mentions": [[p, names.index(n), form(p)] for p, n in told], "entries": entries, "marks": [[p, entries.index(n), form(p)] for p, n in marked], "letters": [min(20, t[1] - t[0]) for t in tokens], "sentences": [[a, b - a] for a, b in sentences if b > a], "paragraphs": paragraphs,
            "speech": [[a := at(x["start"]), a + x["words"], x["turn"]] for x in speech if x["level"] == 1 and x["words"]]}, v, lambda key: None


def _fill(text, values, words_of) -> str:
    def one(m):
        key = m[1]
        x = values[key] if key in values else words_of(key[5:]) if key.startswith("word:") else None
        if x is None:
            raise Refused(f"No run gives the number '{key}'. There are: {', '.join(sorted(values))}")
        return num(x if isinstance(x, int) else round(x, 1))
    return re.sub(r"\{([^{}]+)\}", one, str(text or ""))


def _fonts() -> str:
    out = []
    for family, name, weight in (("Story Serif", "serif", "400 900"), ("Story Sans", "sans", "400 700")):
        for part, span in (("georgian", "U+0589,U+10A0-10FF,U+1C90-1CBF,U+2D00-2D2F"), ("latin", "U+0000-00FF,U+2000-206F")):
            code = base64.b64encode((HERE / "fonts" / f"{name}-{part}.woff2").read_bytes()).decode()
            out.append(f'@font-face{{font-family:"{family}";font-weight:{weight};{"font-stretch:62.5% 100%;" if name == "serif" else ""}src:url(data:font/woff2;base64,{code}) format("woff2");unicode-range:{span}}}')
    return "".join(out)


def write(conn, sheet: dict, *, private=False) -> str:
    """The page as one HTML text."""
    kind = sheet.get("kind")
    if kind not in KINDS:
        raise Refused(f"Unknown kind of story '{kind}'. There are: {', '.join(KINDS)}")
    row = conn.execute("SELECT d.title, x.may_export_derived, x.may_show_full, x.snippet_chars FROM document d JOIN rights_record x ON x.id=d.rights_id WHERE d.id=%s", (sheet.get("document"),)).fetchone()
    if row is None:
        raise Refused(f"There is no document {sheet.get('document')}")
    if not row[1] and not private:
        raise Refused(f"The rights record does not allow numbers from document {sheet['document']} to leave the program. For your own use add --private")
    runs = _runs(conn, sheet)
    body = conn.execute("SELECT body FROM representation WHERE id=%s", (next(iter(runs.values()))["representation"],)).fetchone()[0]
    limit = OPENING if row[2] else min(OPENING, row[3])       # quotations stay within the rights record
    data, values, words_of = {"verse": _verse, "voices": _voices}[kind](conn, sheet, runs, body, limit)
    fill = lambda s: _fill(s, values, words_of)
    steps, beside = [], 1
    for s in sheet.get("steps") or []:
        if str(s.get("scene")).split(":")[0] not in SCENES[kind]:
            raise Refused(f"Unknown scene '{s.get('scene')}'. There are: {', '.join(SCENES[kind])}")
        show, against = s.get("show") or [], s.get("against") or []
        if unknown := [x for x in show + against if x not in data["names"] + data.get("entries", [])]:
            raise Refused(f"'{unknown[0]}' is neither in the register of characters nor in the list of words")
        chapter = s.get("at") or (str(s["scene"]).split(":") + [""])[1] or beside
        if kind == "voices" and not (str(chapter).isdigit() and 1 <= int(chapter) <= len(data["chapters"])):
            raise Refused(f"There is no chapter {chapter}")
        beside = int(chapter) if kind == "voices" else 1
        steps.append({"scene": str(s["scene"]), "at": beside, "show": show, "against": against, "title": fill(s.get("title")), "text": fill(s.get("text"))})
    data |= {"title": str(sheet.get("title") or row[0]), "steps": steps, "values": {k: v for k, v in values.items() if isinstance(v, int | float)}, "runs": {k: [r["run"], r["method_version"]] for k, r in runs.items()}}
    page = (HERE / f"{kind}.html").read_text(encoding="utf-8")
    note = "პირადი ასლი: ტექსტის უფლებების ჩანაწერი მის გავრცელებას არ უშვებს." if not row[1] else ""
    parts = {"TITLE": escape(data["title"]), "WORK": escape(str(row[0])), "LEAD": escape(fill(sheet.get("lead"))), "LIMITS": escape(fill(sheet.get("limits"))), "PRIVATE": note,
             "RUNS": escape(", ".join(f"{labels.METHODS[k].name if k in labels.METHODS else study.ANALYSES[k].method.name} ({r['run']})" for k, r in runs.items())), "FONTS": _fonts(),
             "STEPS": "".join(f'<section class="step" data-i="{i}"><div><h2>{escape(s["title"])}</h2><p>{escape(s["text"])}</p></div></section>' for i, s in enumerate(steps)),
             "DATA": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")}
    return re.sub(r"\[\[([A-Z]+)\]\]", lambda m: parts[m[1]], page)
