"""From finished runs to the data that the forms of one family share.

An adapter never analyses anew. It joins the tables of the run with places in the same text and the same division into words that the run read.
What is only counted or matched for drawing is named in `derived`, so that the page can say so.
"""
import bisect
from collections import defaultdict
from difflib import SequenceMatcher

from .. import labels, study
from ..claims import shown
from ..narrative import divisions
from ..runs import Refused
from . import registry

MOST_WORDS = 400                       # figures of one cloud; more cannot be told apart
WIDEST = 1500                          # letters of one passage that the page shows


def _run(conn, n: int) -> dict:
    r = study.show_run(conn, n)
    if r["status"] != "succeeded":
        raise Refused(f"Run {n} is not a finished analysis")
    return r


def _inputs(conn, n: int) -> dict[int, dict]:
    """document -> title, representation, division into words and labels, as the run read them. The parameters name the division, not the document."""
    targets = conn.execute("SELECT parameters->'targets' FROM analysis_run WHERE id=%s", (n,)).fetchone()[0]
    rows = {z: (d, title, r, length) for z, d, title, r, length in conn.execute("""SELECT z.id, d.id, d.title, r.id, length(r.body) FROM tokenization z JOIN representation r ON r.id=z.representation_id
        JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id WHERE z.id = ANY(%s)""", ([t[0] for t in targets],))}
    return {rows[z][0]: {"document": rows[z][0], "title": rows[z][1], "representation": rows[z][2], "length": rows[z][3], "tokenization": z, "labels": lab or {}} for z, lab, *_ in targets}


def _body(conn, representation: int) -> str:
    return conn.execute("SELECT body FROM representation WHERE id=%s", (representation,)).fetchone()[0]


def _units(conn, body: str, titles=None) -> list:
    """Chapters as [start, end, title], or nothing if the text names none."""
    if not divisions.headings(body):
        return []
    found, named = divisions.chapters(body), divisions.headings(body)
    return [[s, e, next((body[a:b].strip(" .\n#") for a, b in named if s <= a < e), str(i))] for i, (s, e) in enumerate(found, 1)] if len(found) > 1 else []


def _characters(conn, runs, inputs) -> dict:
    r, text = runs[0], next(iter(inputs.values()))
    res, facts = r["results"], r["results"]["facts"]
    names = [x["character"] for x in sorted(_first_unit(res["characters"]), key=lambda x: (-x["mentions"], x["character"]))]
    at = {n: i for i, n in enumerate(names)}
    body = _body(conn, text["representation"])
    paragraphs = divisions.paragraphs(body)
    starts, used, places = [s for s, _ in paragraphs], {}, []
    for name, a, b in conn.execute("SELECT DISTINCT e.preferred_label, m.start_pos, m.end_pos FROM mention m JOIN entity e ON e.id=m.entity_id WHERE m.run_id=%s ORDER BY 2, 3", (facts["register_run"],)):
        i = bisect.bisect_right(starts, a) - 1
        if name in at and i >= 0 and a < paragraphs[i][1]:
            places.append([at[name], a, b, used.setdefault(i, len(used))])
    units = _units(conn, body)
    titles = {s for s, _ in divisions.headings(body)}
    everything = [[s, e] for s, e in paragraphs if s not in titles]      # also those without a name, so that silence is seen
    kind = "chapters"
    verse = sum(body[s:e].split("\n", 1)[0].strip().isdigit() for s, e in everything) > len(everything) / 2       # numbered stanzas
    if len(units) != len(facts["slices"]["titles"]):       # the run cut the text otherwise: then ten equal parts by letters, and the page says so
        units, kind = [[len(body) * i // 10, len(body) * (i + 1) // 10, str(i + 1)] for i in range(10)], "parts"
    first = _first_unit(res["pairs"])
    return {"document": text["document"], "title": text["title"], "length": text["length"], "names": names, "mentions": [next(x["mentions"] for x in res["characters"] if x["character"] == n) for n in names],
            "units": units, "unit_kind": kind, "together": first[0]["unit"] if first else "paragraphs", "places": places, "paragraphs": [list(paragraphs[i]) for i in used], "everything": everything, "verse": verse,
            "pairs": [[at[x["pair"][0]], at[x["pair"][1]], x["together"], x["expected"], x["p"]] for x in first if x["pair"][0] in at and x["pair"][1] in at],
            "derived": ["ხსენებათა ადგილები აღებულია პერსონაჟების იმავე სიიდან, რომელიც ანალიზმა წაიკითხა"]}


def _first_unit(rows):
    """A network run may count by paragraphs and by stretches of words. The forms show the first way."""
    return [x for x in rows if x["unit"] == rows[0]["unit"]] if rows else []


def _style(conn, runs, inputs) -> dict:
    r = runs[0]
    res, settings = r["results"], r["parameters"]["settings"]
    order = [x["document"] for x in res["texts"]]
    d = {"texts": [{"document": x["document"], "title": x["title"], "words": x["words"], "labels": x["labels"] or {}, "x": x.get("x"), "y": x.get("y")} for x in res["texts"]],
         "distances": [[order.index(x["a"]), order.index(x["b"]), x["distance"]] for x in res["distances"]], "measure": res["facts"]["distance"], "derived": []}
    if (share := res["facts"].get("explained_by_two_axes")) and all(t["x"] is not None for t in d["texts"]):
        d["share"] = share
    kind, n, _ = f"{settings['features']}::".split(":", 2)
    if kind == "words" and n == "1" and not settings.get("sample"):   # other features are not whole words, and a sample drawn by lot is not stored
        words = [x["feature"] for x in res["features"]]
        counts = {t["tokenization"]: defaultdict(int) for t in inputs.values()}
        for z, form, k in conn.execute("SELECT tokenization_id, translate(form, %s, ''), count(*) FROM token WHERE tokenization_id = ANY(%s) AND kind='word' GROUP BY 1, 2", ("()[]{}<>⟨⟩", list(counts))):
            counts[z][form] += k
        total = {w: sum(counts[inputs[x]["tokenization"]][w] for x in order) for w in words}
        words = sorted(words, key=lambda w: (-total[w], w))[:MOST_WORDS]
        d |= {"words": words, "counts": [[counts[inputs[x]["tokenization"]][w] for w in words] for x in order]}
        d["derived"].append("სიტყვების სიხშირე დათვლილია სიტყვებად იმავე დაყოფიდან, რომელიც ანალიზმა წაიკითხა")
    return d


def _words(conn, runs, inputs) -> dict:
    ids = list(inputs)
    d = {"words": [], "texts": [{"document": i, "title": inputs[i]["title"], "words": 0, "labels": inputs[i]["labels"]} for i in ids], "counts": [], "places": [], "derived": []}
    for r in runs:
        rows = {x["document"]: x for x in r["results"]["by_text"]}
        for t in d["texts"]:
            t["words"] = rows[t["document"]]["words"]
            t["labels"].setdefault("stage", labels.VALUES.get(rows[t["document"]]["period"], rows[t["document"]]["period"]))
        d["words"].append({"run": r["run"], "word": r["results"]["facts"]["word"], "count": r["results"]["facts"]["count"]})
        d["counts"].append([rows[i]["count"] for i in ids])
        d["places"].append([(rows[i]["places"] or [None])[len(rows[i]["places"] or [None]) // 2] for i in ids])
    if len({w["word"] for w in d["words"]}) < len(d["words"]):
        raise Refused("Two of these runs count the same word")
    d["derived"].append("მაგალითად ნაჩვენებია სიტყვის შუა ადგილი თითოეულ ტექსტში: ის რიგით არის არჩეული და არა შინაარსით")
    twice = [t for t, in conn.execute("SELECT DISTINCT d.title FROM import_problem p JOIN document_version v ON v.run_id=p.run_id JOIN document d ON d.id=v.document_id WHERE p.code='repeated-passage' AND d.id = ANY(%s) ORDER BY 1", (ids,))]
    if twice:
        d["derived"].append(f"ამ ტექსტების ფაილში მონაკვეთები ორჯერ წერია და ორჯერ დაითვალა: {', '.join(twice)}")
    return d


def _alike(a: str, b: str) -> bool:
    return a == b or min(len(a), len(b)) > 3 and SequenceMatcher(None, a, b).ratio() >= .75


def _links(a: list, b: list) -> list:
    """Which word stands for which: pairs in the order of both texts, with 1 if the spelling is the same and 0 if it only resembles."""
    n, m = len(a), len(b)
    like = [[2 if a[i][0] == b[j][0] else 1 if _alike(a[i][0], b[j][0]) else 0 for j in range(m)] for i in range(n)]
    best = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1], best[i + 1][j + 1] + like[i][j] if like[i][j] else 0)
    out, i, j = [], 0, 0
    while i < n and j < m:
        if like[i][j] and best[i][j] == best[i + 1][j + 1] + like[i][j]:
            out.append([a[i][1], a[i][2], b[j][1], b[j][2], like[i][j] - 1])
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return out


def _echoes(conn, runs, inputs) -> dict:
    r = runs[0]
    rows = r["results"]["passages"]
    if not rows:
        raise Refused(f"Run {r['run']} found no shared passages, so there is nothing to draw")
    about = r["parameters"]["settings"].get("about")
    weight = defaultdict(int)
    for x in rows:
        weight[x["document"]] += 1
        weight[x["other_document"]] += 1
    base = about if about in inputs else max(weight, key=lambda k: (weight[k], -k))
    flip = lambda x: x if x["document"] == base else {**x, **{k: x["other_" + k] for k in ("document", "start", "end")}, **{"other_" + k: x[k] for k in ("document", "start", "end")}}
    mine = sorted((flip(x) for x in rows if base in (x["document"], x["other_document"])), key=lambda x: (x["start"], x["other_document"]))
    others = sorted({x["other_document"] for x in mine}, key=lambda d: (-weight[d], d))
    words = {}
    for d in [base, *others]:                          # (form, start, end) of every word, once per text
        words[d] = conn.execute("SELECT form, start_pos, end_pos FROM token WHERE tokenization_id=%s AND kind='word' ORDER BY ord", (inputs[d]["tokenization"],)).fetchall()
    firsts = {d: [w[1] for w in v] for d, v in words.items()}

    def inside(d, a, b):
        i = bisect.bisect_left(firsts[d], a)
        out = []
        while i < len(words[d]) and words[d][i][2] <= b:
            out.append(words[d][i])
            i += 1
        return out
    body = _body(conn, inputs[base]["representation"])
    paragraphs = divisions.paragraphs(body)
    starts, out = [s for s, _ in paragraphs], []
    for x in mine:
        a, b = inside(base, x["start"], x["end"]), inside(x["other_document"], x["other_start"], x["other_end"])
        here = {i for i, w in enumerate(a) if any(_alike(w[0], v[0]) for v in b)}
        there = {i for i, w in enumerate(b) if any(_alike(w[0], v[0]) for v in a)}
        p, q = bisect.bisect_right(starts, x["start"]) - 1, bisect.bisect_right(starts, x["end"] - 1) - 1
        out.append({"start": x["start"], "end": x["end"], "text": others.index(x["other_document"]), "from": x["other_start"], "to": x["other_end"], "class": x["class"], "shared": x["shared_words"], "score": round(x["score"], 1),
                    "marks": [[a[i][1], a[i][2]] for i in sorted(here)], "other_marks": [[b[i][1], b[i][2]] for i in sorted(there)], "links": _links(a, b), "paragraphs": [list(paragraphs[i]) for i in range(max(0, p), q + 1)]})
    facts = r["results"]["facts"]
    return {"document": base, "title": inputs[base]["title"], "length": inputs[base]["length"], "units": _units(conn, body), "texts": [{k: inputs[d][k] for k in ("document", "title", "length", "labels")} for d in others], "passages": out,
            "chance": facts.get("as_good_in_shuffled_texts"), "derived": ["საერთო სიტყვები მონიშნულია დაწერილობის მსგავსებით (0,75-დან) ანალიზის ნაპოვნ ადგილებში"]}


ADAPTERS = {"characters": _characters, "style": _style, "words": _words, "echoes": _echoes}


def data(conn, numbers: list[int]) -> dict:
    """The data of one or more runs of the same family, with what must be said about them."""
    if not numbers or len(set(numbers)) < len(numbers):
        raise Refused("Name each run once")
    runs = [_run(conn, n) for n in numbers]
    family = registry.family_of(runs[0]["method"])
    if family is None:
        raise Refused(f"The results of run {numbers[0]} have no form to explore yet")
    if any(registry.family_of(r["method"]) != family for r in runs):
        raise Refused("These runs answer different questions and cannot stand in one picture")
    if len(runs) > registry.FAMILIES[family]["runs"]:
        raise Refused(f"This picture takes at most {registry.FAMILIES[family]['runs']} run(s)")
    inputs = _inputs(conn, numbers[0])
    if any({t["tokenization"] for t in _inputs(conn, n).values()} != {t["tokenization"] for t in inputs.values()} for n in numbers[1:]):
        raise Refused("These runs counted different texts. Compare only runs over the same corpus")
    d = ADAPTERS[family](conn, runs, inputs)
    editions = {i: s for i, s in conn.execute("SELECT DISTINCT ON (subject_id) subject_id, value->>'status' FROM document_metadata WHERE property='edition' AND subject_id = ANY(%s) ORDER BY subject_id, id DESC", (list(inputs),))}
    about = labels.METHODS[runs[0]["method"]]
    return {"family": family, "runs": numbers, "data": d, "forms": [f.code for f in registry.of_family(family) if all(d.get(k) for k in f.extra)],
            "about": {"name": about.name, "limits": about.limits, "texts": len(inputs), "words": sum(t.get("words", 0) for t in d.get("texts", []) if isinstance(t, dict)) or None,
                      "warnings": list(dict.fromkeys(labels.warning(w) for r in runs for w in r["parameters"].get("warnings") or [])), "derived": d.pop("derived"),
                      "editions_unknown": sum(editions.get(i) != "known" for i in inputs), "maturity": runs[0]["maturity"], "closed": sorted({x for n in numbers for x in study.closed_documents(conn, n)}), "method": f"{runs[0]['method']} {runs[0]['method_version']}",
                      "settings": {labels.SETTINGS.get(k, k): v for k, v in (runs[0]["parameters"].get("settings") or {}).items() if v not in ("", None)}}}


def places(got: dict) -> list[tuple[int, int, int]]:
    """Every passage a reader can open in the forms of this data."""
    d, out = got["data"], []
    if got["family"] == "characters":
        out = [(d["document"], *p) for p in d["paragraphs"]]
    elif got["family"] == "words":
        out = [(t["document"], at, at + len(w["word"])) for w, row in zip(d["words"], d["places"]) for t, at in zip(d["texts"], row) if at is not None]
    elif got["family"] == "echoes":
        out = [(d["document"], *p) for x in d["passages"] for p in x["paragraphs"]] + [(d["texts"][x["text"]]["document"], x["from"], x["to"]) for x in d["passages"]]
    return list(dict.fromkeys(out))


def passages(conn, wanted, *, own_copies=False, around=70) -> list[dict]:
    """The words at these places, as far as the rights record of each text allows. A single word comes with its neighbours."""
    if len(wanted) > 400:
        raise Refused("Ask for at most 400 passages at a time")
    bodies = {}
    for d in {w[0] for w in wanted}:
        rid = study.find_tokenization(conn, d)[1]
        bodies[d] = conn.execute("SELECT r.body, d.title, x.may_show_full, x.snippet_chars FROM representation r JOIN document_version v ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id JOIN rights_record x ON x.id=d.rights_id WHERE r.id=%s", (rid,)).fetchone()
    out = []
    for d, s, e in wanted:
        body, title, full, limit = bodies[d]
        if not 0 <= s < e <= len(body):
            raise Refused(f"Choose a place between 0 and {len(body)}")
        a, b = s, e
        if e - s < 30:                                 # whole words around it
            a, b = max(0, s - around), min(len(body), e + around)
            while a and a < s and not body[a - 1].isspace():
                a += 1
            while b < len(body) and b > e and not body[b].isspace():
                b -= 1
        b = min(b, a + WIDEST)
        out.append({"document": d, "title": title, "start": s, "end": e, "from": a, "text": shown(body[a:b], full or own_copies, limit)})
    return out
