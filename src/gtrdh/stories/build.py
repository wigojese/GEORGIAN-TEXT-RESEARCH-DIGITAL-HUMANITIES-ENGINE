"""A visual story of one work: findings one after another, each with its figure, drawn from stored runs.

The sheet names the runs and holds the words of the author of the story. Numbers in these words are written as {names}
and filled from the runs; a name that no run gives is refused. The page is one file and loads nothing from outside.
"""
import base64
import bisect
import re
from collections import Counter
from html import escape
from itertools import accumulate, combinations
from pathlib import Path

import yaml

from .. import labels, study
from ..analysis import verse
from ..charts import num
from ..runs import Refused
from . import figures as fig

HERE = Path(__file__).parent
KINDS = {"verse": ("verse",), "prose": ("speech", "narrative")}            # runs that each kind of story cannot do without
OWN = ("verse", "speech", "narrative", "characters", "themes")              # read this text alone; style, reuse and authorship read a corpus with it
QUOTE = 90                                                                  # letters of a quotation at most

_COMMON = """  - figure: presence              # where names of the register and entries of the list stand along the text
    show: []
    title: ''
    text: '{name:X}, {word:Y}'
  - figure: ties                  # who is named together; {tie:X+Y}
    show: []
    title: ''
    text: ''
  - figure: nearest               # style: how far the other texts of the corpus stand; {near:1}, {near:1:title}
    by: author                    # or: text
    title: ''
    text: ''
  - figure: shared                # reuse: passages in common with each text, in 10,000 of its words; {shared:TITLE}
    top: 8
    title: ''
    text: ''
  - figure: parallels             # reuse: pairs of passages; find: words of this text, in: title of the other text
    pairs: [{find: '', in: ''}]
    title: ''
    text: ''
  - figure: quotes                # places of this text; find: words as they stand in it
    items: [{find: '', label: ''}]
    title: ''
    text: ''
limits: ''
"""
TEMPLATES = {
    "verse": """# Visual story of a poem. Numbers are written as {names}; the program fills them from the runs.
kind: verse
document: 0
runs: {verse: 0, characters: 0, themes: 0, style: 0, reuse: 0}      # all but verse may be left out
title: ''
colour: '#e08a00'                 # ground of the title
lead: 'What the work is, in plain words. {stanzas} სტროფი.'
story: ''                         # what happens in it
sections:                         # title: what was found; text: what it means; note: how far to trust it
  - {figure: rhythm, examples: [1, 2], title: '', text: '', note: ''}         # numbers of stanzas
  - {figure: kinds, title: '', text: '{high}, {low}, {one_kind}, {by_chance}'}
  - {figure: borders, title: '', text: '{high:border:4}, {low:border:5}, {high:rhyme:2}'}
  - {figure: along, show: [], title: '', text: ''}                           # entries of the list in 20 equal parts of the poem
""" + _COMMON,
    "prose": """# Visual story of a prose work. Numbers are written as {names}; the program fills them from the runs.
kind: prose
document: 0
runs: {speech: 0, narrative: 0, characters: 0, themes: 0, style: 0, reuse: 0, authorship: 0}   # all but speech and narrative may be left out
title: ''
colour: '#e08a00'                 # ground of the title
lead: 'What the work is, in plain words. {words} სიტყვა.'
story: ''                         # what happens in it
sections:                         # title: what was found; text: what it means; note: how far to trust it
  - {figure: speech, title: '', text: '{speech}, {chapter:1:speech}, {chapter:1:sentence}, {chapter:1:turns}', note: ''}
  - {figure: habits, show: [], title: '', text: '{habit:X}, {habit:X:others}, {won:AUTHOR}'}   # authorship: words that spoke for the author
""" + _COMMON}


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
        mine = [x[1] for x in row if x[0] == sheet["document"]]
        if not mine or (name in OWN and len(row) > 1):
            raise Refused(f"Run {n} does not read document {sheet['document']}" + (" alone" if name in OWN else ""))
        out[name] = {**r, "representation": mine[0]}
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


class Work:
    """One text as the figures need it: its units (stanzas or paragraphs) and what stands in them."""

    def __init__(self, conn, sheet, runs, body):
        self.conn, self.sheet, self.runs, self.body = conn, sheet, runs, body
        self.names, told = _mentions(conn, runs)
        self.entries, marked = _entries(runs)
        self.found = sorted(told + marked)
        self.units, self.chapters, self.values = [], [], {}
        getattr(self, f"_{sheet['kind']}")()
        starts = [u["start"] for u in self.units]
        for u in self.units:
            u["has"] = Counter()
        self.places = {n: [] for n in self.names + self.entries}
        for at, n in self.found:
            i = bisect.bisect_right(starts, at) - 1
            if i >= 0 and at < self.units[i]["end"]:           # a name in a heading is the editor's
                self.units[i]["has"][n] += 1
                self.places[n].append(self.place(at))
        for sign, order in (("name", self.names), ("word", self.entries)):
            for n in order:
                self.values[f"{sign}:{n}"] = len(self.places[n])
                self.values[f"{sign}:{n}:units"] = sum(n in u["has"] for u in self.units)
                for i, (_, a, b) in enumerate(self.chapters if sheet["kind"] == "prose" else (), 1):
                    self.values[f"{sign}:{n}:{i}"] = sum(a <= p < b for p in self.places[n])
                held = [i for i, u in enumerate(self.units) if n in u["has"]]
                if len(held) > 1:
                    gap, i = max((b - a - 1, a) for a, b in zip(held, held[1:], strict=False))
                    self.values |= {f"gap:{n}": gap, f"gap:{n}:from": i + 1, f"gap:{n}:to": i + gap + 2}
        self._corpus()

    def _verse(self):
        r = self.runs["verse"]["results"]
        lines = {s[0][0]: [self.body[a:b] for a, b in s] for s in verse.stanzas(self.body)}
        seen, v = set(), self.values
        for s in r["stanzas"]:
            words = "".join(re.findall("[ა-ჿ]", self.body[s["start"]:s["end"]]))
            if words in seen:
                continue                                   # the file holds this stanza twice
            seen.add(words)
            before = self.body[:s["start"]].rstrip().rsplit("\n", 1)[-1].strip(" .")
            self.units.append({"start": s["start"], "end": s["end"], "kind": s["kind"], "number": int(before) if before.isdigit() else len(self.units) + 1, "rhyme": s["rhyme_syllables"], "lines": lines[s["start"]]})
        by = {k: [u for u in self.units if u["kind"] == k] for k in fig.KIND}
        v |= {"stanzas": len(self.units), "doubled": len(r["stanzas"]) - len(self.units), "lines": sum(len(u["lines"]) for u in self.units), "one_kind": 100 * r["facts"]["one_kind"], "by_chance": 100 * r["facts"]["by_chance"],
              **{k: len(x) for k, x in by.items()}, "exceptions": len(by["mixed"]) + len(by["other"])}
        for k in ("high", "low"):
            v |= {f"{k}:rhyme:{n}": _share(sum(u["rhyme"] == n for u in by[k]), len(by[k])) for n in range(1, 7)}
            woven = [[int(c) for c in _weave(x)] for u in by[k] for x in u["lines"]]
            v[f"{k}:odd"] = _share(sum(c for w in woven for c in w if c % 2), sum(map(sum, woven)))
            ends = Counter(n for w in woven for n in set(accumulate(w)))
            v |= {f"{k}:border:{n}": _share(ends[n], len(woven)) for n in range(1, 17)}
        self.chapters = [(" ".join(self.body[a:b].split()), a, b) for a, b in verse.headings(self.body)]

    def _prose(self):
        units, said = self.runs["narrative"]["results"]["units"], self.runs["speech"]["results"]
        title = self.conn.execute("SELECT title FROM document WHERE id=%s", (self.sheet["document"],)).fetchone()[0]
        self.units = [{"start": m.start(), "end": m.end()} for m in re.finditer(r"[^\n]*[ა-ჿ][^\n]*", self.body) if m[0].strip(" #*_") != title]      # the title is not a paragraph
        self.values |= {"words": said["facts"]["words"], "turns": said["facts"]["turns"], "speech": 100 * said["facts"]["share_of_words"], "chapters": len(units), "paragraphs": len(self.units)}
        for i, u in enumerate(units, 1):
            self.values |= {f"chapter:{i}:words": u["words"], f"chapter:{i}:speech": 100 * u["speech_share"], f"chapter:{i}:sentence": u["sentence_length"], f"chapter:{i}:longest": u["longest_turn"], **{f"chapter:{i}:{k}": u[k] for k in ("turns", "questions", "exclamations")}}
        self.chapters = [(str(u["title"]), u["start"] / len(self.body), u["end"] / len(self.body)) for u in units]

    def _corpus(self):
        v, this = self.values, self.sheet["document"]
        self.near, self.shared, self.habits, self.passages = {}, [], [], []
        if "style" in self.runs:
            r = self.runs["style"]["results"]
            self.texts = {x["document"]: (x["title"], (x["labels"] or {}).get("author") or x["title"]) for x in r["texts"]}
            self.near = {x["b"] if x["a"] == this else x["a"]: x["distance"] for x in r["distances"] if this in (x["a"], x["b"])}
            v["texts"] = len(self.near)
            for i, n in enumerate(sorted(self.near, key=self.near.get), 1):
                v |= {f"near:{i}": round(self.near[n], 2), f"near:{i}:title": self.texts[n][0], f"near:{i}:author": self.texts[n][1]}
        if "reuse" in self.runs:
            r = self.runs["reuse"]["results"]
            turn = lambda x: x if x["document"] == this else {**x, "document": this, "start": x.get("other_start"), "end": x.get("other_end"), "other_document": x["document"], "other_start": x.get("start"), "other_end": x.get("end"), "other_title": x.get("title")}
            mine = [turn(x) for x in r["texts"] if this in (x["document"], x["other_document"])]
            self.passages = [turn(x) for x in r["passages"] if this in (x["document"], x["other_document"])]
            size = dict(self.conn.execute("SELECT z.representation_id, count(*) FROM tokenization z JOIN token t ON t.tokenization_id=z.id AND t.kind='word' WHERE z.id=ANY(%s) GROUP BY 1", ([t[0] for t in self.runs["reuse"]["parameters"]["targets"]],)).fetchall())
            self.layer = dict(self.conn.execute("SELECT v.document_id, i.representation_id FROM run_input i JOIN representation p ON p.id=i.representation_id JOIN document_version v ON v.id=p.document_version_id WHERE i.run_id=%s", (self.runs["reuse"]["run"],)).fetchall())
            self.shared = sorted(((x["other_title"], x["passages"], 1e4 * x["passages"] / size[self.layer[x["other_document"]]]) for x in mine), key=lambda x: -x[2])
            v["shared"] = sum(x[1] for x in self.shared)
            for t, n, rate in self.shared:
                v |= {f"shared:{t}": n, f"shared:{t}:rate": rate}
        if "authorship" in self.runs:
            r = self.runs["authorship"]["results"]
            self.habits = [(x["feature"], tuple(100 * x[k] for k in ("disputed_percent", "candidate_percent", "others_percent"))) for x in r["evidence"]]
            for w, (mine, author, others) in self.habits:
                v |= {f"habit:{w}": mine, f"habit:{w}:author": author, f"habit:{w}:others": others}
            for a in {x["author"] for x in r["scores"]}:
                v[f"won:{a}"] = 100 * min(x["share_of_rounds_won"] for x in r["scores"] if x["author"] == a)
                v[f"won:{a}:most"] = 100 * max(x["share_of_rounds_won"] for x in r["scores"] if x["author"] == a)
            v["named_right"] = 100 * min(x["known_named_right"] for x in r["checks"])
            v["named_wrong"] = 100 * max(x["known_named_wrong"] for x in r["checks"])

    def place(self, at) -> float:
        """From 0 to 1. In a poem stanzas are counted, so that a stanza written twice in the file takes no room."""
        if self.sheet["kind"] == "prose":
            return at / len(self.body)
        return max(0, bisect.bisect_right([u["start"] for u in self.units], at) - 1) / len(self.units)

    def where(self, at) -> str:
        i = bisect.bisect_right([u["start"] for u in self.units], at) - 1
        if self.sheet["kind"] == "verse":
            return f"სტროფი {self.units[max(0, i)]['number']}"
        return f"თავი {next((n for n, a, b in self.chapters if a <= self.place(at) < b), '')}"

    def tied(self, a, b) -> int:
        return sum(a in u["has"] and b in u["has"] for u in self.units)

    def number(self, key):
        """A value that is worked out only when a text asks for it."""
        sign, _, rest = key.partition(":")
        chosen = rest.split("+")
        if sign not in ("tie", "word", "name") or not set(chosen) <= set(self.places):
            return None
        return self.tied(*chosen) if sign == "tie" and len(chosen) == 2 else sum(any(n in u["has"] for n in chosen) for u in self.units) if sign != "tie" else None


def _limit(conn, document) -> int:
    full, letters = conn.execute("SELECT x.may_show_full, x.snippet_chars FROM document d JOIN rights_record x ON x.id=d.rights_id WHERE d.id=%s", (document,)).fetchone()
    return QUOTE if full else min(QUOTE, letters)               # quotations stay within the rights record


def _figure(w: Work, s: dict) -> str:
    kind, code = w.sheet["kind"], s.get("figure")
    needs = {"rhythm": "verse", "kinds": "verse", "borders": "verse", "along": "verse", "speech": "prose"}
    if code is None:
        return ""
    if code not in FIGURES or needs.get(code, kind) != kind:
        raise Refused(f"Unknown figure '{code}'. There are: {', '.join(f for f in FIGURES if needs.get(f, kind) == kind)}")
    show = s.get("show") or []
    if unknown := [x for x in show if x not in w.places and code != "habits"]:
        raise Refused(f"'{unknown[0]}' is neither in the register of characters nor in the list of words")
    ends = ("სტროფი 1", f"სტროფი {len(w.units)}")
    lacking = {"nearest": not w.near, "shared": not w.shared, "parallels": not w.passages, "habits": not w.habits}
    if lacking.get(code):
        raise Refused(f"The figure '{code}' needs a run of: {({'nearest': 'style', 'habits': 'authorship'}).get(code, 'reuse')}")
    if code == "presence":
        return fig.presence([(n, w.places[n], fig.COLOURS[i % 4]) for i, n in enumerate(show)], w.chapters, ends)
    if code == "ties":
        pairs = {(a, b): k for a, b in combinations(show, 2) if (k := w.tied(a, b))}
        return fig.ties(show, {n: w.values.get(f"name:{n}") for n in show}, pairs, "სტროფში" if kind == "verse" else "აბზაცში")
    if code == "nearest":
        return fig.nearest(w.texts, w.near, w.sheet["document"], s.get("by", "author") == "author")
    if code == "shared":
        own = {t for t, a in getattr(w, "texts", {}).values() if a == getattr(w, "texts", {}).get(w.sheet["document"], ("", None))[1]}
        rows = w.shared[:s.get("top", 8)]
        return fig.bars([(t, float(rate), t in own if len(own) > 1 else True) for t, _, rate in rows]) + fig.table(("ნაწარმოები", "საერთო ადგილი", "10 000 სიტყვაზე"), [(t, n, float(rate)) for t, n, rate in w.shared])
    if code == "habits":
        known = dict(w.habits)
        if unknown := [x for x in show if x not in known]:
            raise Refused(f"'{unknown[0]}' is not among the words that the run of authorship lists: {', '.join(known)}")
        return fig.habits([(x, known[x]) for x in show or list(known)[:5]], s.get("names") or ("ეს ტექსტი", "ავტორის სხვა ტექსტები", "სხვა ავტორები"))
    if code == "parallels":
        return fig.parallels([_parallel(w, x) for x in s.get("pairs") or []])
    if code == "quotes":
        out = []
        for x in s.get("items") or []:
            at = w.body.find(x["find"])
            if at < 0:
                raise Refused(f"These words are not in the text: {x['find']}")
            if len(x["find"]) > (room := _limit(w.conn, w.sheet["document"])):
                raise Refused(f"The quotation is longer than the {room} letters that the rights record allows: {x['find']}")
            out.append((w.place(at), w.where(at), x.get("label", ""), fig.cut(x["find"], room)))
        return fig.quotes(out)
    if code == "speech":
        v = w.values
        return fig.speech([(n, v[f"chapter:{i}:words"], v[f"chapter:{i}:speech"], v[f"chapter:{i}:sentence"]) for i, (n, _, _) in enumerate(w.chapters, 1)])
    if code == "rhythm":
        chosen = []
        for n in s.get("examples") or []:
            u = next((u for u in w.units if u["number"] == n), None)
            if u is None or u["kind"] not in ("high", "low"):
                raise Refused(f"There is no stanza {n} in high or low shairi")
            if len(u["lines"][0]) > _limit(w.conn, w.sheet["document"]):
                raise Refused(f"The rights record does not allow to show the first line of stanza {n}")
            chosen.append((u["kind"], n, [(x, k) for x in verse.WORD.findall(u["lines"][0]) if (k := verse.syllables(x))]))
        return fig.rhythm(chosen)
    if code == "kinds":
        return fig.kinds([u["kind"] for u in w.units])
    if code == "borders":
        return fig.borders({k: [w.values[f"{k}:border:{i}"] for i in range(1, 16)] for k in ("high", "low")})
    rows = []
    for n in show:
        v = [0] * 20
        for i, u in enumerate(w.units):
            v[i * 20 // len(w.units)] += n in u["has"]
        rows.append((n, sum(v), v))
    return fig.along(rows, ends)


FIGURES = ("presence", "ties", "nearest", "shared", "habits", "parallels", "quotes", "speech", "rhythm", "kinds", "borders", "along")


def _parallel(w, x):
    at = w.body.find(x["find"])
    there = [p for p in w.passages if w.titles[p["other_document"]] == x["in"]]
    hit = [p for p in there if p["start"] <= at < p["end"]]
    if at < 0 or not hit:
        raise Refused(f"The run found no passage at '{x['find']}' that is shared with '{x['in']}'")
    p = max(hit, key=lambda p: p["score"])
    other = w.conn.execute("SELECT body FROM representation WHERE id=%s", (w.layer[p["other_document"]],)).fetchone()[0]
    text = lambda body, a, b, d: fig.cut(body[a:b], _limit(w.conn, d), " / " if w.sheet["kind"] == "verse" else " ")
    return (w.title, text(w.body, p["start"], p["end"], w.sheet["document"])), (x["in"], text(other, p["other_start"], p["other_end"], p["other_document"]))


def _fill(text, w: Work) -> str:
    def one(m):
        key = m[1]
        x = w.values[key] if key in w.values else w.number(key)
        if x is None:
            raise Refused(f"No run gives the number '{key}'. There are: {', '.join(sorted(w.values))}")
        return x if isinstance(x, str) else num(x if isinstance(x, int) or key.startswith("near:") else round(x, 1))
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
    row = conn.execute("SELECT d.title, x.may_export_derived FROM document d JOIN rights_record x ON x.id=d.rights_id WHERE d.id=%s", (sheet.get("document"),)).fetchone()
    if row is None:
        raise Refused(f"There is no document {sheet.get('document')}")
    runs = _runs(conn, sheet)
    closed = {d for r in runs.values() for d in study.closed_documents(conn, r["run"])}
    if closed and not private:
        raise Refused(f"The rights record does not allow numbers from document {', '.join(map(str, sorted(closed)))} to leave the program. For your own use add --private")
    body = conn.execute("SELECT body FROM representation WHERE id=%s", (next(iter(runs.values()))["representation"],)).fetchone()[0]
    w = Work(conn, sheet, runs, body)
    w.title, w.titles = str(row[0]), dict(conn.execute("SELECT id, title FROM document"))
    paragraphs = lambda s, c="": "".join(f"<p{c}>{escape(x)}</p>" for x in _fill(s, w).split("\n") if x.strip())
    sections = sheet.get("sections") or []
    if any(not s.get("title") for s in sections):
        raise Refused("Every section needs a title that says what was found")
    found = "".join(f'<li><a href="#s{i}">{escape(_fill(s["title"], w))}</a></li>' for i, s in enumerate(sections, 1))
    title, colour = str(sheet.get("title") or row[0]), str(sheet.get("colour") or "#e08a00")
    if not re.fullmatch("#[0-9a-fA-F]{6}", colour):
        raise Refused(f"A colour is written like #c8102e, not '{colour}'")
    light = sum(c * int(colour[i:i + 2], 16) for i, c in ((1, .299), (3, .587), (5, .114))) > 120
    parts = {"COLOUR": colour, "INK": "#000" if light else "#fff", "LETTERS": str(max(map(len, title.split()))), "TITLE": escape(title), "WORK": escape(w.title), "LEAD": paragraphs(sheet.get("lead")), "STORY": paragraphs(sheet.get("story")), "FOUND": found, "LIMITS": paragraphs(sheet.get("limits")), "FONTS": _fonts(),
             "PRIVATE": "პირადი ასლი: ტექსტის უფლებების ჩანაწერი მის გავრცელებას არ უშვებს." if closed else "",
             "RUNS": escape(", ".join(f"{labels.METHODS[k].name if k in labels.METHODS else study.ANALYSES[k].method.name} ({r['run']})" for k, r in runs.items())),
             "SECTIONS": "".join(f'<section id="s{i}" class="f-{escape(str(s.get("figure") or "words"))}"><div class="say"><h2>{escape(_fill(s["title"], w))}</h2>{paragraphs(s.get("text"))}</div><figure>{_figure(w, s)}{paragraphs(s.get("note"), " class=note")}</figure></section>' for i, s in enumerate(sections, 1))}
    return re.sub(r"\[\[([A-Z]+)\]\]", lambda m: parts[m[1]], (HERE / "page.html").read_text(encoding="utf-8"))
