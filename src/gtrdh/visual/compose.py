"""From finished analyses to a proposed storyboard, and from a proposal to a story only through a person's decisions.

The program itself writes a plain first draft. A language model may write a better one from the brief, which holds numbers and
names but no passages. Either way the proposal is held against the stored results: every number needs a fact that says it, and
every picture must be drawable. A proposal is never a story. Each section waits until a person accepts, changes or rejects it.
"""
import json
import re
from typing import Literal

from psycopg.types.json import Jsonb
from pydantic import Field, ValidationError, model_validator

from .. import labels, study
from ..runs import Refused, agent
from . import adapters, registry, saved, spec

DIRECTIONS = {
    "text": ("ტექსტი წინა პლანზე", "როცა მთავარი სიტყვებია და არა რაოდენობა"),
    "space": ("სივრცე", "როცა კითხვა სიახლოვეზეა: ვინ ვისთან დგას"),
    "time": ("დრო", "როცა ერთი და იგივე რამ რამდენიმე პერიოდში იზომება"),
    "levels": ("სამი სიშორე", "როცა ერთსა და იმავე მასალას მთლიანად, თავებად და აბზაცებად ვკითხულობთ"),
    "parallel": ("გვერდიგვერდ", "როცა ორი ტექსტი ან ადგილი ერთმანეთს უნდა შედარდეს"),
    "experiment": ("ცდა", "როცა არც ერთი ჩვეული ფორმა არ პასუხობს კითხვას"),
}
NUMBER = re.compile(r"(?<![\w№])\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?")
QUOTED = re.compile(r"[„“\"]([^„“”\"]+)[“”\"]")


class Planned(spec.Strict):
    """One section as it is proposed, with the reasons a reviewer needs."""
    kind: Literal["text", "steps", "travel", "across", "pair", "explore"]
    title: spec.Short
    text: str = ""
    form: str | None = None
    runs: list[int] = Field([], max_length=12)
    state: dict[str, spec.Value] = {}
    steps: list[spec.Step] = Field([], max_length=20)
    side: Literal["left", "right"] = "left"
    ground: spec.Colour | None = None
    trust: spec.Words
    evidence: list[str] = Field(min_length=1)      # ids of the facts behind its words
    needs: spec.Words                              # what the reader must know before this section
    raises: spec.Words                             # the question it raises
    why_form: spec.Words                           # why this picture and not another
    interaction: str = ""
    on_scroll: str = ""
    visible_text: str = ""                         # which passages of the text the reader can see here
    leads_to: str = ""
    uncertainty: spec.Words


class Start(spec.Strict):
    kind: Literal["poster", "picture", "beside", "passage"] = "poster"
    form: str | None = None
    runs: list[int] = Field([], max_length=12)
    state: dict[str, spec.Value] = {}


class Proposal(spec.Strict):
    version: Literal[1] = 1
    title: spec.Short
    question: spec.Short
    introduction: spec.Words
    evidence: list[str] = Field(min_length=1)      # facts behind the introduction and the conclusion
    direction: Literal["text", "space", "time", "levels", "parallel", "experiment"]
    why_direction: spec.Words
    opening: Start = Start()
    sections: list[Planned] = Field(min_length=1, max_length=12)
    limitations: list[spec.Words] = Field(min_length=1)
    conclusion: str = ""
    colour: spec.Colour = "#ffffff"
    display: Literal["black", "thin"] = "black"

    @model_validator(mode="after")
    def _ground(self):
        spec.light(self.colour)
        return self


# ---------- what the stored results say ----------
def groups(conn, runs: list[int]) -> list[list[int]]:
    """Runs that one picture can hold together: words counted over the same texts. Every other run stands alone."""
    out, words = [], []
    for n in dict.fromkeys(runs):
        family = registry.family_of(study.show_run(conn, n)["method"])
        if family is None:
            raise Refused(f"The results of run {n} have no form to explore yet")
        (words if registry.FAMILIES[family]["runs"] > 1 else out).append(n if registry.FAMILIES[family]["runs"] > 1 else [n])
    return out + ([words] if words else [])


def num(x: float, d: int = 0) -> str:
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def _characters(d, say):
    n, part = d["names"], "სტროფი" if d["verse"] else "აბზაცი"
    parts = [i for *_, i in ((u[2],) for u in d["units"])]
    unit = lambda at: next((k for k in range(len(d["units"]) - 1, -1, -1) if d["units"][k][0] <= at), 0)
    say(f"{d['title']}: {len(parts)} {'თავი' if d['unit_kind'] == 'chapters' else 'თანაბარი მონაკვეთი'}, {num(len(d['everything']))} {part}. სახელი წერია {num(len(d['paragraphs']))}-ში.", "levels", {})
    for i, name in enumerate(n[:10]):
        seen = [unit(p[1]) for p in d["places"] if p[0] == i]
        peak = max(set(seen), key=lambda k: (seen.count(k), -k))
        say(f"{name}: {d['mentions'][i]} ხსენება. პირველად თავში {parts[min(seen)]}, ბოლოს თავში {parts[max(seen)]}. ყველაზე ხშირად თავში {parts[peak]}: {seen.count(peak)}.", "falls", {"who": i})
    pairs = sorted(d["pairs"], key=lambda p: -p[2])
    for a, b, together, expected, p in [x for x in pairs if x[4] < .05][:6] + [x for x in pairs if x[4] >= .05][:3]:
        say(f"{n[a]} და {n[b]}: ერთად {together} ადგილას, შემთხვევით მოსალოდნელი {num(expected, 1)}, p = {num(p, 4)}. {'შემთხვევითზე მეტია' if p < .05 else 'შემთხვევითისგან არ განსხვავდება'}.", "matrix", {"who": a, "with": b})


def _style(d, say):
    t = [x["title"] for x in d["texts"]]
    say(f"{len(t)} ტექსტი, {len(d['words'])} ყველაზე ხშირი სიტყვა. უგრძესია {num(max(x['words'] for x in d['texts']))} სიტყვა, უმოკლესი {num(min(x['words'] for x in d['texts']))}.", "bodies", {})
    if d.get("share"):
        say(f"ორ ღერძზე ტექსტების სხვაობის {num(100 * d['share'])}% ეტევა.", "map", {})
    far = sorted(d["distances"], key=lambda x: x[2])
    for word, (a, b, v) in [("ყველაზე ახლო წყვილი", far[0]), ("ყველაზე შორი წყვილი", far[-1])]:
        say(f"{word}: {t[a]} და {t[b]}, მანძილი {num(v, 2)}.", "distances", {"centre": a})
    for i in range(min(6, len(t))):
        mine = sorted((v, b if a == i else a) for a, b, v in d["distances"] if i in (a, b))
        say(f"{t[i]}: უახლოესია {t[mine[0][1]]} ({num(mine[0][0], 2)}){f', მერე {t[mine[1][1]]} ({num(mine[1][0], 2)})' if len(mine) > 1 else ''}. უშორესია {t[mine[-1][1]]} ({num(mine[-1][0], 2)}).", "map" if d.get("share") else "bodies", {"centre": i})
    if d.get("counts"):
        rate = [[1e4 * c / x["words"] for c in row] for row, x in zip(d["counts"], d["texts"])]
        rest = lambda w: sum(r[w] for r in rate[1:]) / (len(rate) - 1)
        for w in sorted(range(len(d["words"])), key=lambda w: -abs(rate[0][w] - rest(w)))[:8]:
            say(f"„{d['words'][w]}“: {t[0]} {num(rate[0][w], 1)} ყოველ 10 000 სიტყვაზე, დანარჩენი ტექსტების საშუალო {num(rest(w), 1)}.", "bodies", {"word": w})


def _words(d, say):
    by = "period" if any("period" in t["labels"] for t in d["texts"]) else next(iter(d["texts"][0]["labels"]), "")
    parts = {}
    for i, t in enumerate(d["texts"]):
        parts.setdefault(t["labels"].get(by, "მითითებული არ არის"), []).append(i)
    age = ["ძველი", "კლასიკური", "საშუალი", "აღორძინება", "XIX-XX", "თანამედროვე"]
    parts = dict(sorted(parts.items(), key=lambda x: age.index(x[0]) if x[0] in age else 99))
    size = {k: sum(d["texts"][i]["words"] for i in v) for k, v in parts.items()}
    say(f"{len(d['texts'])} ტექსტი. " + "; ".join(f"{k}: {len(v)} ტექსტი, {num(size[k])} სიტყვა" for k, v in parts.items()) + ".", "strips", {"word": 0})
    for w, x in enumerate(d["words"]):
        say(f"„{x['word']}“ ყოველ 10 000 სიტყვაზე: " + ", ".join(f"{k} {num(1e4 * sum(d['counts'][w][i] for i in v) / size[k], 1)}" for k, v in parts.items()) + ".", "strips", {"word": w})


def _echoes(d, say):
    p, names = d["passages"], dict(registry.CLASSES)
    count = lambda k: sum(x["class"] == k for x in p)
    say(f"{d['title']}: {len(p)} საერთო ადგილი {len(d['texts'])} ტექსტთან. " + ", ".join(f"{v.lower()} {count(k)}" for k, v in names.items() if count(k)) + ".", "bridges", {})
    for i in sorted(range(len(d["texts"])), key=lambda i: -sum(x["text"] == i for x in p))[:6]:
        say(f"{d['texts'][i]['title']}: {sum(x['text'] == i for x in p)} საერთო ადგილი.", "bridges", {"text": i})
    for i in sorted(range(len(p)), key=lambda i: -p[i]["score"])[:8]:
        links = p[i]["links"]
        say(f"ადგილი {num(100 * p[i]['start'] / d['length'], 1)}%-ზე და {d['texts'][p[i]['text']]['title']}: {names[p[i]['class']].lower()}, {len(links)} სიტყვა შეესაბამება, {sum(x[4] for x in links)} ერთნაირად წერია.", "parallel", {"passage": i})


FACTS = {"characters": _characters, "style": _style, "words": _words, "echoes": _echoes}


def facts(conn, runs: list[int]) -> tuple[list[dict], list[dict]]:
    """Plain sentences with numbers, each with the runs and the picture that shows it. Returns also the data they were read from."""
    out, all_ = [], []
    for g in groups(conn, runs):
        got = adapters.data(conn, g)
        all_.append(got)

        def say(text, form, state, kind="result"):
            out.append({"id": f"f{len(out) + 1}", "kind": kind, "says": text, "runs": g, "form": form if form in got["forms"] else got["forms"][0], "state": state if form in got["forms"] else {}})
        FACTS[got["family"]](got["data"], say)
        for w in (*got["about"]["warnings"], *got["about"]["derived"], got["about"]["limits"]):
            say(w, got["forms"][0], {}, "limit")
        if got["about"]["editions_unknown"]:
            say(f"გამოცემა უცნობია: {got['about']['editions_unknown']} ტექსტი {got['about']['texts']}-დან.", got["forms"][0], {}, "limit")
    return out, all_


def recommend(all_: list[dict]) -> list[dict]:
    """Which ways of telling suit these data, best first. The reason is the shape of the data and the question, never the genre of the text."""
    points, why = dict.fromkeys(DIRECTIONS, 0), {}

    def give(k, n, reason):
        points[k] += n
        why.setdefault(k, []).append(reason)
    for got in all_:
        d = got["data"]
        if got["family"] == "characters":
            silent = 1 - len(d["paragraphs"]) / max(1, len(d["everything"]))
            give("levels", 3 if len(d["units"]) >= 8 and len(d["everything"]) >= 200 else 1, f"ტექსტს {len(d['units'])} ნაწილი და {num(len(d['everything']))} აბზაცი აქვს, ერთ ეკრანზე მხოლოდ სხვადასხვა სიშორიდან ეტევა")
            give("space", 1, f"{len(d['names'])} პერსონაჟი ერთმანეთთან მიმართებაშიც ჩანს")
            if silent > .5:
                give("levels", 1, f"აბზაცების {num(100 * silent)}%-ში სახელი არ წერია და ეს სიჩუმეც უნდა ჩანდეს")
        elif got["family"] == "style":
            give("space", 3, f"{len(d['texts'])} ტექსტის ყოველ წყვილს მანძილი აქვს" + (f", მაგრამ სიბრტყეზე სხვაობის {num(100 * d['share'])}% ჩანს, ამიტომ ზუსტი მანძილიც საჭიროა" if d.get("share") else ""))
            give("parallel", 1, "ორი ტექსტის სიტყვები ერთსა და იმავე ადგილებზე შეიძლება დაიდოს")
        elif got["family"] == "words":
            parts = {t["labels"].get("period") for t in d["texts"]} - {None}
            give("time" if len(parts) > 2 else "parallel", 3, f"{len(d['words'])} სიტყვა {len(parts)} პერიოდშია დათვლილი" if parts else "სიტყვები ჯგუფებშია დათვლილი, პერიოდი არ წერია")
        else:
            exact = sum(p["class"] in ("exact_quotation", "near_quotation") for p in d["passages"])
            give("parallel", 3, f"{len(d['passages'])} ადგილიდან ყოველს ორი მხარე აქვს")
            give("text", 2 if exact >= 5 else 1, f"{exact} ადგილი ციტატაა ან თითქმის ციტატა, მათი წაკითხვა რიცხვზე მეტს ამბობს")
    if len(all_) > 1:
        give("text", 1, f"{len(all_)} სხვადასხვა ანალიზი ერთ სურათში არ თავსდება და მათ ტექსტი აკავშირებს")
    return [{"direction": k, "name": DIRECTIONS[k][0], "when": DIRECTIONS[k][1], "points": points[k], "why": why.get(k) or ["ამ მონაცემებისთვის სხვა მიმართულებას მეტი საფუძველი აქვს"]} for k in sorted(DIRECTIONS, key=lambda k: -points[k])]


# ---------- a first draft and a brief ----------
PLAN = {
    "characters": (("travel", "falls", "ტექსტს თავიდან ბოლომდე მიჰყვება, ამიტომ ჩანს, როდის იწერება სახელი პირველად"), ("steps", "matrix", "წყვილი მხოლოდ მაშინ ითვლება ხშირად, როცა შემთხვევითზე მეტია, და ეს ცხრილში უკეთ ჩანს"), ("explore", "levels", "მკითხველი თვითონ ჩადის თავიდან აბზაცამდე")),
    "style": (("steps", "map", "ჯერ მთელი სურათი ჩანს, მერე ზუსტი მანძილი ერთი ტექსტიდან"), ("explore", "distances", "ცხრილში არც ერთი მანძილი არ იკარგება")),
    "words": (("steps", "strips", "ყოველი ტექსტი ცალკე ჩანს, ამიტომ საშუალო რიცხვი მკითხველს არ ატყუებს"), ("explore", "dial", "ორი სიტყვა ერთმანეთის პირისპირ დგას")),
    "echoes": (("steps", "parallel", "სიტყვები გვერდიგვერდ დგას და შეცვლილი ფორმა მაშინვე ჩანს"), ("travel", "bridges", "ჩანს, ტექსტის რომელი ნაწილი მეორდება სხვაგან"), ("explore", "lines", "მკითხველი თვითონ ტექსტს კითხულობს")),
}


def draft(conn, runs: list[int]) -> tuple[Proposal, list[dict]]:
    """A plain storyboard by fixed rules. It repeats the facts and interprets nothing, so it is a skeleton for a person to write on."""
    known, all_ = facts(conn, runs)
    direction = recommend(all_)[0]
    sections, limits, first = [], [], []
    for got in all_:
        mine = [f for f in known if f["runs"] == got["runs"]]
        weak = [f for f in mine if f["kind"] == "limit"]
        limits += [f["says"] for f in weak if f["says"] not in limits]
        first.append(mine[0])
        for kind, form, why in PLAN[got["family"]]:
            if form not in got["forms"]:
                kind, form, why = "explore", got["forms"][0], "ამ ანალიზიდან მხოლოდ ეს სურათი იხაზება"
            own = [f for f in mine if f["form"] == form and f["kind"] == "result"][:4] or mine[:1]
            f = registry.FORMS[form]
            steps = [{"text": x["says"], "state": x["state"]} for x in own] if kind == "steps" else []
            sections.append(Planned(kind=kind, title=f.name, text=f"{f.shows}.", form=form, runs=got["runs"], state={} if kind != "steps" else own[0]["state"], steps=steps, side="right" if len(sections) % 2 else "left",
                                    trust=f"{f.hides}.", evidence=[x["id"] for x in own], needs="რა ტექსტია და რა დაითვალა" if not sections else "წინა მონაკვეთის დასკვნა", raises=registry.FAMILIES[got["family"]]["question"], why_form=f"{why}.",
                                    interaction=f.actions, on_scroll={"steps": "ყოველ აბზაცთან სურათის არჩევანი იცვლება", "travel": "სურათი ტექსტს ასო-ასო მიჰყვება"}.get(kind, ""), visible_text="არჩეული ადგილები მთავარი ტექსტიდან", leads_to="", uncertainty=(weak[0]["says"] if weak else got["about"]["limits"])))
    question = registry.FAMILIES[all_[0]["family"]]["question"]
    p = Proposal(title=(all_[0]["data"].get("title") or labels.METHODS[study.show_run(conn, all_[0]["runs"][0])["method"]].name)[:200], question=question, introduction="\n".join(f["says"] for f in first), evidence=[f["id"] for f in first],
                 direction=direction["direction"], why_direction=". ".join(direction["why"]) + ".", sections=sections, limitations=limits or ["ერთი ანალიზი ერთ კითხვას პასუხობს."])
    return p, known


BRIEF = """You are drafting a storyboard for an interactive page about Georgian texts. A person will review every section: you propose, they decide.

Rules
- Use only the facts below. Do not add numbers, dates, names, quotations or scholarship of your own. No passages of the texts are given, because their rights record does not allow sending them to a model: do not quote any.
- Every number you write must stand in a fact whose id you list under "evidence" of that section. For the introduction and the conclusion use the top-level "evidence". Write numbers as in the facts (decimal comma).
- Say what the facts show and no more. Nearness in style is not authorship. Standing together is not friendship. A shared passage does not show who borrowed. Facts of kind "limit" must reach the reader.
- The number of sections is not fixed. Use as many as the argument needs, in the order it needs, and no two in a row with the same kind and form without a reason.
- Choose a form because it answers the question of the section, and say why under "why_form". Do not choose it by the genre of the text.
- Write all text for the reader in plain Georgian: short sentences, no slogans, no long dashes.
- Answer with one JSON object that follows the schema, and nothing else.

Kinds of section: text (no picture), steps (the picture stays, each step sets its state), travel (the picture follows the scroll; only {travels}), across (three or more panels read sideways), pair (two or three states side by side), explore (the reader has all controls).
Openings: poster (words alone), picture (picture under the title), beside (picture beside the title), passage (a passage as the opening; not for style).
"state" sets the controls of a form. Names, units, texts, words, paragraphs and passages are given by their position, counted from 0.
"""


def brief(conn, runs: list[int]) -> tuple[str, list[dict], list[dict]]:
    """What a language model gets: facts, forms and rules. Numbers taken from a text may leave only if its rights record says so."""
    known, all_ = facts(conn, runs)
    if closed := sorted({d for g in all_ for d in g["about"]["closed"]}):
        raise Refused(f"The rights record does not allow the export of derived data for document(s) {', '.join(map(str, closed))}")
    forms = [f for g in all_ for f in g["forms"]]
    lists = {"names": "names", "texts": "texts", "words": "words"}
    out = [BRIEF.format(travels=", ".join(f.code for f in registry.FORMS.values() if f.travels)), "Directions, as the program orders them for these data"]
    out += [f"- {r['direction']} ({r['points']}): {r['when']}. {'; '.join(r['why'])}" for r in recommend(all_)]
    out += ["", "Facts"] + [f"{f['id']} [{f['kind']}] runs {f['runs']}, form {f['form']}, state {json.dumps(f['state'])}: {f['says']}" for f in known]
    out += ["", "Forms"]
    for code in dict.fromkeys(forms):
        f = registry.FORMS[code]
        out.append(f"- {code}: {f.shows}. Hides: {f.hides}. Controls: " + "; ".join(f"{c.name} ({c.kind}{', ' + '/'.join(v for v, _ in c.values) if c.values else ', from ' + c.source if c.source else ''})" for c in f.controls))
    for g in all_:
        d = g["data"]
        out += ["", f"Positions in runs {g['runs']}"]
        for key in lists:
            if d.get(key):
                out.append(f"{key}: " + ", ".join(f"{i} {x if isinstance(x, str) else x.get('title') or x.get('word')}" for i, x in enumerate(d[key][:200])))
    out += ["", "JSON schema", json.dumps(Proposal.model_json_schema(), ensure_ascii=False)]
    return "\n".join(out), known, all_


# ---------- holding a proposal against the results ----------
def read(text: str) -> Proposal:
    """The answer of a model, with or without a fence around it."""
    body = text.strip()
    if m := re.search(r"```(?:json)?\s*\n(.*?)```", body, re.S):
        body = m[1]
    try:
        data = json.loads(body)
    except json.JSONDecodeError as e:
        raise Refused(f"The proposal is not JSON: line {e.lineno}") from None
    return Proposal.model_validate(data)


def _values(text: str) -> list[tuple[float, int]]:
    out = []
    for m in NUMBER.findall(text):
        x = m.replace("\u00a0", "").replace(" ", "").replace(",", ".")
        out.append((float(x), len(x.partition(".")[2])))
    return out


def unsupported(text: str, says: list[str]) -> list[str]:
    """Numbers in a text that none of the given facts contains. A rounded number counts as said."""
    have = [v for s in says for v, _ in _values(s)]
    return [num(v, d) for v, d in _values(text) if not any(round(h, d) == v or abs(h - v) < 1e-9 for h in have)]


def _quotes(conn, text: str, all_: list[dict], says: list[str]) -> list[str]:
    """Quotations of three words or more that stand in no text of these runs."""
    long = [q for q in QUOTED.findall(text) if len(q.split()) > 2 and not any(q in s for s in says)]
    if not long:
        return []
    docs = {d for g in all_ for d, *_ in adapters.places(g)} | {t["document"] for g in all_ for t in g["data"].get("texts", []) if isinstance(t, dict)}
    flat = lambda s: " ".join(re.findall(r"\w+", s))
    bodies = [flat(conn.execute("SELECT body FROM representation WHERE id=%s", (study.find_tokenization(conn, d)[1],)).fetchone()[0]) for d in docs]
    return [q for q in long if not any(flat(q) in b for b in bodies)]


def section_of(p: Planned, origin: int | None = None) -> spec.Section:
    view = spec.View(title=p.title, form=p.form, runs=p.runs, state=p.state) if p.form else None
    return spec.Section(kind=p.kind, title=p.title, text=p.text, view=view, steps=p.steps, side=p.side, ground=p.ground, trust=p.trust, origin=origin)


def words_of(s) -> str:
    return "\n".join([s.title, s.text, s.trust, *(x.text for x in s.steps)])


def review(conn, p: Proposal, known: list[dict], all_: list[dict]) -> dict:
    """What is wrong with each part, in the order of the sections. An empty list means that the program found nothing, not that it is true."""
    by, runs = {f["id"]: f for f in known}, {n for g in all_ for n in g["runs"]}

    def told(ids, text, out):
        if strange := [i for i in ids if i not in by]:
            out.append(f"There is no fact {', '.join(strange)}")
        says = [by[i]["says"] for i in ids if i in by]
        if x := unsupported(text, says):
            out.append(f"No cited fact holds the number {'; '.join(x)}")
        if x := _quotes(conn, text, all_, says):
            out.append(f"No text of these analyses holds the quotation {'; '.join(x)}")

    def drawn(f, out):
        try:
            f()
        except ValidationError as e:
            out.append(labels.sheet_errors(e.errors()))
        except Refused as e:
            out.append(str(e))
    general, sections = [], []
    told(p.evidence, "\n".join([p.title, p.question, p.introduction, p.conclusion]), general)
    limits = [f["says"] for f in known]
    for x in p.limitations:
        if y := unsupported(x, limits):
            general.append(f"No cited fact holds the number {'; '.join(y)}")

    def one(section, opening=None):
        story = spec.Story(title="x", question="x", introduction="x", limitations=["x"], sections=[section], **({"opening": opening} if opening else {}))
        spec.check_story(conn, story, {"-".join(map(str, g["runs"])): g for g in all_})
    plain = spec.Section(kind="text", title="x", text="x")
    if p.opening.kind != "poster":
        drawn(lambda: one(plain, opening_of(p)), general)
    if set(p.opening.runs) - runs:
        general.append("The proposal names runs outside its brief")
    for s in p.sections:
        out = []
        told(s.evidence, words_of(s), out)
        if set(s.runs) - runs:
            out.append("The proposal names runs outside its brief")
        else:
            drawn(lambda: one(section_of(s)), out)
        sections.append(list(dict.fromkeys(out)))
    return {"general": list(dict.fromkeys(general)), "sections": sections}


def opening_of(p: Proposal) -> spec.Opening:
    return spec.Opening(kind=p.opening.kind, view=spec.View(title=p.title, form=p.opening.form or "", runs=p.opening.runs, state=p.opening.state) if p.opening.kind != "poster" else None)


# ---------- keeping it ----------
def save(conn, p: Proposal, runs: list[int], *, maker: str, by: str) -> int:
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    if not maker.strip():
        raise Refused("Say who wrote the proposal: the name of the model or the program")
    known, _ = facts(conn, runs)
    with conn.transaction():
        n = conn.execute("INSERT INTO visual_proposal (title, body, facts, maker, created_by) VALUES (%s,%s,%s,%s,%s) RETURNING id", (p.title, Jsonb(p.model_dump()), Jsonb(known), maker.strip(), agent(conn, by))).fetchone()[0]
        for r in dict.fromkeys(runs):
            conn.execute("INSERT INTO visual_proposal_run VALUES (%s,%s)", (n, r))
    conn.commit()
    return n


def get(conn, n: int) -> dict:
    row = conn.execute("SELECT p.id, p.body, p.facts, p.maker, a.preferred_name, p.created_at, (SELECT array_agg(run_id ORDER BY run_id) FROM visual_proposal_run WHERE visual_proposal_id=p.id), (SELECT array_agg(visual_story_id ORDER BY visual_story_id) FROM visual_decision WHERE visual_proposal_id=p.id) FROM visual_proposal p JOIN agent a ON a.id=p.created_by WHERE p.id=%s", (n,)).fetchone()
    if row is None:
        raise Refused(f"There is no proposal {n}")
    x = dict(zip(("id", "proposal", "facts", "maker", "by", "at", "runs", "stories"), row))
    return {**x, "proposal": Proposal.model_validate(x["proposal"]), "stories": x["stories"] or []}


def listing(conn) -> list[dict]:
    return [dict(zip(("id", "title", "maker", "at", "sections", "stories"), r)) for r in conn.execute("SELECT p.id, p.title, p.maker, p.created_at, jsonb_array_length(p.body->'sections'), COALESCE((SELECT array_agg(visual_story_id ORDER BY 1) FROM visual_decision WHERE visual_proposal_id=p.id), '{}') FROM visual_proposal p ORDER BY p.id DESC")]


def story_of(p: Proposal, n: int | None = None) -> spec.Story:
    """The proposal written as a story, for the editor. It is not saved by this."""
    return spec.Story(title=p.title, question=p.question, introduction=p.introduction, direction=p.direction, opening=opening_of(p), sections=[section_of(s, i) for i, s in enumerate(p.sections)], limitations=p.limitations, conclusion=p.conclusion, colour=p.colour, display=p.display, proposal=n)


def sheet_of(p: Proposal, n: int) -> dict:
    """The same for the editor on the page. A section that cannot be drawn comes without a picture, so that a person can choose one."""
    rows = [section_of(s, i).model_dump() if not _undrawable(s) else {**s.model_dump(include={"kind", "title", "text", "steps", "side", "ground", "trust"}), "view": None, "origin": i, "hidden": False} for i, s in enumerate(p.sections)]
    try:
        opening = opening_of(p).model_dump()
    except ValidationError:
        opening = {"kind": "poster", "view": None}
    return {**p.model_dump(include={"title", "question", "introduction", "direction", "limitations", "conclusion", "colour", "display"}), "version": 1, "opening": opening, "sections": rows, "proposal": n}


def _same(a: spec.Section, b: spec.Section) -> bool:
    strip = lambda s: s.model_dump(exclude={"origin", "hidden"})
    return strip(a) == strip(b)


def decide(conn, n: int, story: spec.Story, decisions: list[str], *, by: str) -> int:
    """Save the story a person made of a proposal. Every section must have a decision, and an untouched part with a fault does not pass."""
    x = get(conn, n)
    p, known = x["proposal"], x["facts"]
    if len(decisions) != len(p.sections) or set(decisions) - {"accepted", "rejected"}:
        raise Refused("Decide about every section of the proposal first")
    faults = review(conn, p, known, facts(conn, x["runs"])[1])
    kept = {s.origin: s for s in story.sections if s.origin is not None}
    if len(kept) != sum(s.origin is not None for s in story.sections) or set(kept) != {i for i, d in enumerate(decisions) if d == "accepted"}:
        raise Refused("The sections of the story and the decisions do not agree")
    record = []
    for i, d in enumerate(decisions):
        changed = d == "accepted" and not _same(kept[i], section_of(p.sections[i], i)) if not _undrawable(p.sections[i]) else d == "accepted"
        if d == "accepted" and not changed and faults["sections"][i]:
            raise Refused(f"Section {i + 1} of the proposal has a fault and was not changed: {faults['sections'][i][0]}")
        record.append("edited" if changed else d)
    general = ("title", "question", "introduction", "conclusion", "limitations", "opening")
    mine = story_of(p) if not any(map(_undrawable, p.sections)) and not faults["general"] else None
    if faults["general"] and (story.title, story.question, story.introduction, story.conclusion, story.limitations) == (p.title, p.question, p.introduction, p.conclusion, p.limitations):
        raise Refused(f"The beginning of the proposal has a fault and was not changed: {faults['general'][0]}")
    edited = [k for k in general if mine is None or getattr(mine, k) != getattr(story, k)]
    story = story.model_copy(update={"proposal": n})
    order = [s.origin for s in story.sections]
    keep = lambda number: conn.execute("INSERT INTO visual_decision (visual_story_id, visual_proposal_id, decisions, created_by) VALUES (%s,%s,%s,%s)", (number, n, Jsonb({"sections": record, "order": order, "general": edited}), agent(conn, by)))
    return saved.save_story(conn, story, by=by, also=keep)


def _undrawable(s: Planned) -> bool:
    try:
        section_of(s)
    except ValidationError:
        return True
    return False
