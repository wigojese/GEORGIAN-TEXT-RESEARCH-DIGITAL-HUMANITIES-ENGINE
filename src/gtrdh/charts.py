"""Pictures of stored results as plain SVG. The same picture goes into the interface and into a report.

Every mark carries data-tip, and where it stands for a place also data-doc and data-at, so that the interface can lead back to the text.
Colours are the validated default palette of the project; the interface replaces them in dark mode through the class names.
"""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from html import escape
from math import ceil, cos, floor, log10, radians, sqrt

import networkx as nx

from . import labels

WIDTH = 760
FONT = 'font-family="Noto Sans Georgian, DejaVu Sans, sans-serif"'
FILL = {"s1": "#257de0", "s2": "#f47230", "s3": "#00b894", "s0": "#a9b1b0"}
RAMP = ("#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e")
INK, SOFT, RULE, RULE2, SURFACE = "#191919", "#5c6665", "#dde2e1", "#b4bcbb", "#ffffff"


@dataclass(frozen=True)
class Figure:
    id: str
    title: str
    note: str                          # what is drawn, how, and what it does not say
    table: str                         # the table of the run that holds the numbers
    svg: str


def _n(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def num(x) -> str:
    """A number as a reader expects it in Georgian: comma for decimals, unbroken space for thousands."""
    if x is None:
        return "-"
    if isinstance(x, int) or (abs(x) >= 100 and x == int(x)):
        return f"{int(x):,}".replace(",", "\u00a0")
    a = abs(x)
    if a < 1e-9:
        return "0"
    s = f"{x:,.0f}" if a >= 100 else f"{x:.1f}" if a >= 10 else f"{x:.2f}" if a >= 0.1 or x == 0 else f"{x:.2g}"
    s = s.replace(",", "\u00a0")
    return (s.rstrip("0").rstrip(".") if "." in s and "e" not in s else s).replace(".", ",")


def _wide(s: str) -> float:
    """Rough width of a label at 12 units, Georgian letters being wide."""
    return sum(7.6 if "ა" <= c <= "ჿ" or c > "\u2e00" else 6.6 for c in s)


def cut(s, room: float) -> str:
    s = " ".join(str(s).split())
    if _wide(s) <= room:
        return s
    while s and _wide(s) + 8 > room:
        s = s[:-1]
    return s.rstrip() + "…"


def _t(x, y, s, cls="ink", anchor="start", size=12, extra=""):
    return f'<text x="{_n(x)}" y="{_n(y)}" class="{cls}" fill="{INK if cls == "ink" else SOFT}" text-anchor="{anchor}" font-size="{size}"{extra}>{escape(str(s))}</text>'


def _mark(tip, inner, doc=None, at=None):
    where = (f' data-doc="{doc}"' if doc is not None else "") + (f' data-at="{at}"' if at is not None else "")
    return f'<g class="m" data-tip="{escape(str(tip), quote=True)}"{where}>{inner}<title>{escape(str(tip))}</title></g>'


def _svg(height, body, width=WIDTH, label=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(width)} {_n(height)}" role="img" aria-label="{escape(label, quote=True)}" {FONT} font-size="12"><rect class="surface" width="100%" height="100%" fill="{SURFACE}"/>' + "".join(body) + "</svg>"


def _line(x1, y1, x2, y2, cls="rule", width=1.0, dash=False):
    c = {"rule": RULE, "rule2": RULE2, "soft": SOFT}.get(cls) or FILL[cls]
    return f'<line x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}" class="{cls}" stroke="{c}" stroke-width="{_n(width)}"{" stroke-dasharray=" + chr(34) + "6 4" + chr(34) if dash else ""}/>'


def _ticks(low, high, n=4):
    if high <= low:
        high = low + 1
    raw = (high - low) / n
    p = 10 ** floor(log10(raw))
    step = next(k * p for k in (1, 2, 2.5, 5, 10) if k * p >= raw)
    k = ceil(low / step - 1e-9)
    return [round(i * step, 10) for i in range(k, floor(high / step + 1e-9) + 1)]


def _bar(x, y, w, h, cls="s1"):
    """Square at the baseline, rounded at the data end."""
    r = min(4, w / 2)
    return f'<path class="{cls}" fill="{FILL[cls]}" d="M{x:.1f} {y:.1f}H{x + w - r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}V{y + h - r:.1f}q0 {r:.1f} -{r:.1f} {r:.1f}H{x:.1f}Z"/>'


# ---------- forms ----------

def bars(rows, label="", left=210, unit=""):
    """rows: label, value, tip, document, place"""
    top = max((r[1] for r in rows), default=0) or 1
    room, out, step = WIDTH - left - 90, [], 24
    for i, (name, v, tip, doc, at) in enumerate(rows):
        y = 6 + i * step
        w = room * v / top
        out.append(_mark(tip, f'<rect x="0" y="{y}" width="{WIDTH}" height="{step}" fill="transparent"/>' + _t(left - 8, y + 16, cut(name, left - 14), anchor="end") + (_bar(left, y + 4, w, 16) if w > 0 else "") + _t(left + w + 6, y + 16, num(v), "soft"), doc, at))
    h = 6 + len(rows) * step
    out.insert(0, _line(left, 4, left, h, "rule2"))
    if unit:
        out.append(_t(left, h + 16, unit, "soft", size=12))
    return _svg(h + (24 if unit else 6), out, label=label)


def intervals(rows, label="", left=210, unit="", zero=True):
    """rows: label, middle, low, high, tip, class. A dot with its interval."""
    low, high = min([r[2] for r in rows] + ([0] if zero else [])), max([r[3] for r in rows] + ([0] if zero else []))
    if low == high:
        high = low + 1
    room = WIDTH - left - 30
    x = lambda v: left + room * (v - low) / (high - low)
    h, out = 8 + 24 * len(rows), []
    for t in _ticks(low, high):
        out += [_line(x(t), 4, x(t), h, "rule2" if t == 0 else "rule"), _t(x(t), h + 14, num(t), "soft", "middle", 12)]
    for i, (name, v, a, b, tip, cls) in enumerate(rows):
        y = 20 + 24 * i
        out.append(_mark(tip, f'<rect x="0" y="{y - 12}" width="{WIDTH}" height="24" fill="transparent"/>' + _t(left - 8, y + 4, cut(name, left - 14), anchor="end") + _line(x(a), y, x(b), y, cls, 2)
                         + f'<circle cx="{x(v):.1f}" cy="{y}" r="5" class="{cls}" fill="{FILL[cls]}" stroke="{SURFACE}" stroke-width="2"/>'))
    return _svg(h + (34 if unit else 20), [*out, *([_t(left, h + 30, unit, "soft", size=12)] if unit else [])], label=label)


def heat(names, columns, values, tips, label="", left=170, docs=None):
    """One hue, light for little. An empty cell means none at all."""
    top = max((v for r in values for v in r), default=0) or 1
    w = min(90.0, (WIDTH - left - 10) / max(1, len(columns)))
    slant = any(_wide(str(c)) > w - 4 for c in columns)
    head = (18 + min(110, max(_wide(cut(c, 130)) for c in columns) * 0.75)) if slant else 22
    out = []
    for j, c in enumerate(columns):
        if len(columns) > 60 and j % 10:
            continue
        x = left + w * (j + 0.5)
        out.append(_t(x, head - 8, cut(c, 130), "soft", "start", 12, f' transform="rotate(-45 {_n(x)} {_n(head - 8)})"') if slant else _t(x, head - 8, c, "soft", "middle", 12))
    for i, name in enumerate(names):
        y = head + 24 * i
        out.append(_t(left - 8, y + 16, cut(name, left - 14), anchor="end"))
        for j, v in enumerate(values[i]):
            k = min(len(RAMP) - 1, int(len(RAMP) * v / top)) if v else -1
            fill = f'class="r{k}" fill="{RAMP[k]}"' if v else f'class="none" fill="{RULE}" fill-opacity="0.45"'
            cell = f'<rect x="{left + w * j + 1:.1f}" y="{y + 1}" width="{max(1.0, w - 2):.1f}" height="22" {fill}/>'
            doc, at = docs(i, j) if docs else (None, None)
            out.append(_mark(tips(i, j), cell, doc, at))
    return _svg(head + 24 * len(names) + 6, out, label=label)


def strips(rows, label="", left=210):
    """rows: label, length, [(position, tip, doc, at, class)]. Places along a text."""
    room, out = WIDTH - left - 12, []
    for i, (name, length, places) in enumerate(rows):
        y = 6 + 28 * i
        out += [_t(left - 8, y + 17, cut(name, left - 14), anchor="end"), _line(left, y + 22, left + room, y + 22, "rule2")]
        for p, tip, doc, at, cls in places:
            x = left + room * p / max(1, length)
            out.append(_mark(tip, f'<rect x="{x - 3:.1f}" y="{y + 2}" width="6" height="20" fill="transparent"/><rect x="{x - 0.75:.1f}" y="{y + 4}" width="1.5" height="18" class="{cls}" fill="{FILL[cls]}"/>', doc, at))
    h = 6 + 28 * len(rows)
    return _svg(h + 20, [*out, _t(left, h + 13, "დასაწყისი", "soft", size=12), _t(left + room, h + 13, "დასასრული", "soft", "end", 12)], label=label)


def _legend(names, y, x=0.0):
    out = []
    for cls, name in names:
        name = cut(name, 220)
        out += [f'<circle cx="{_n(x + 5)}" cy="{_n(y - 4)}" r="5" class="{cls}" fill="{FILL[cls]}"/>', _t(x + 15, y, name, "soft")]
        x += 34 + _wide(name)
    return out


def scatter(rows, label=""):
    """rows: x, y, group, name, tip, doc. Three groups in colour, the largest first; the others are grey."""
    big = [g for g, _ in Counter(r[2] for r in rows if r[2]).most_common(3)]
    cls = {g: f"s{i + 1}" for i, g in enumerate(big)}
    xs, ys = [r[0] for r in rows], [r[1] for r in rows]
    span = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
    high = 430
    k = min((WIDTH - 60) / ((max(xs) - min(xs)) or span), (high - 40) / ((max(ys) - min(ys)) or span))
    at = lambda r: (WIDTH / 2 + k * (r[0] - (max(xs) + min(xs)) / 2), 30 + high / 2 - k * (r[1] - (max(ys) + min(ys)) / 2))
    names = [(cls[g], g) for g in big] + ([("s0", "სხვა")] if any(r[2] not in cls for r in rows) else [])
    out = _legend(names, 16) if names else []
    taken = []
    for r in sorted(rows, key=lambda r: r[2] in cls):
        x, y = at(r)
        c = cls.get(r[2], "s0")
        name = cut(r[3], 120)
        box = (x + 8, y - 8, x + 8 + _wide(name), y + 6)
        free = box[2] < WIDTH and not any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in taken) and not any(o is not r and box[0] < at(o)[0] + 5 and at(o)[0] - 5 < box[2] and abs(at(o)[1] - y) < 9 for o in rows)
        if free:
            taken.append(box)
        out.append(_mark(r[4], f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" class="{c}" fill="{FILL[c]}" stroke="{SURFACE}" stroke-width="2"/>' + (_t(x + 8, y + 4, name, "soft", size=12) if free else ""), r[5]))
    return _svg(high + 60, out, label=label)


def graph(nodes, ties, label=""):
    """nodes: name -> (size, tip, doc); ties: (a, b, weight, tip, class). Names stand on a circle, the most connected first."""
    g = nx.Graph()
    g.add_nodes_from(nodes)
    g.add_edges_from((a, b) for a, b, *_ in ties)
    n, order = len(nodes), sorted(nodes, key=lambda x: (-g.degree(x), x))
    # Long rings read badly: neighbours in the ring should be tied, so the order follows the strongest ties.
    place, left = [order[0]], set(order[1:])
    weight = {frozenset((a, b)): w for a, b, w, *_ in ties}
    while left:
        nxt = max(sorted(left), key=lambda x: weight.get(frozenset((x, place[-1])), 0))
        place.append(nxt)
        left.remove(nxt)
    ring = nx.circular_layout(place)
    r = min(215, 90 + 12 * n)
    xy = {k: (WIDTH / 2 + r * x, r + 40 - r * y) for k, (x, y) in ring.items()}
    top, most, out = max((t[2] for t in ties), default=1), max(v[0] for v in nodes.values()) or 1, []
    for a, b, w, tip, cls in sorted(ties, key=lambda t: t[2]):
        (x1, y1), (x2, y2) = xy[a], xy[b]
        out.append(_mark(tip, _line(x1, y1, x2, y2, cls, 1 + 7 * w / top)))
    for k, (size, tip, doc) in nodes.items():
        x, y = xy[k]
        q, side = 5 + 11 * sqrt(size / most), x - WIDTH / 2
        name = cut(k, 170 if abs(side) < 25 else WIDTH / 2 - abs(side) - q - 8)
        text = _t(x, y + (q + 15 if y > r + 40 else -q - 6), name, anchor="middle") if abs(side) < 25 else _t(x + (q + 5 if side > 0 else -q - 5), y + 4, name, anchor="start" if side > 0 else "end")
        out.append(_mark(tip, f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{q:.1f}" class="s1" fill="{FILL["s1"]}" stroke="{SURFACE}" stroke-width="2"/>' + text, doc))
    return _svg(2 * r + 84, out, label=label)


def tree(newick: str, info: dict, label=""):
    """A dendrogram from Newick text. info: document -> (name, tip)."""
    pos, leaves = 0, []

    def read():
        nonlocal pos
        kids = []
        if newick[pos] == "(":
            pos += 1
            kids.append(read())
            while newick[pos] == ",":
                pos += 1
                kids.append(read())
            pos += 1
        m = re.compile(r"([^:,();]*)(?::([\d.eE+-]+))?").match(newick, pos)
        pos = m.end()
        node = [m[1], float(m[2] or 0), kids]
        return node
    root = read()

    def depth(n):
        return max((c[1] + depth(c) for c in n[2]), default=0.0)
    total, left, out = depth(root) or 1, 250, []
    room = WIDTH - left - 20
    x = lambda d: left + room * d / total             # 0 at the leaves

    def draw(n):
        if not n[2]:
            y = 16 + 18 * len(leaves)
            leaves.append(n[0])
            doc = int(re.match(r"\d+", n[0])[0])
            name, tip = info.get(doc, (n[0], n[0]))
            out.append(_mark(tip, f'<rect x="0" y="{y - 9}" width="{left}" height="18" fill="transparent"/>' + _t(left - 8, y + 4, cut(name, left - 14), anchor="end", size=12), doc))
            return y, 0.0
        spots = [draw(c) for c in n[2]]
        here = max(h + c[1] for (_, h), c in zip(spots, n[2]))
        for (y, h), _ in zip(spots, n[2]):
            out.append(_line(x(h), y, x(here), y, "soft", 1.5))
        out.append(_mark(f"მანძილი {num(here)}", _line(x(here), spots[0][0], x(here), spots[-1][0], "soft", 1.5)))
        return sum(y for y, _ in spots) / len(spots), here
    draw(root)
    h = 16 + 18 * len(leaves)
    for t in _ticks(0, total):
        out += [_line(x(t), 4, x(t), h, "rule"), _t(x(t), h + 14, num(t), "soft", "middle", 12)]
    return _svg(h + 22, out[-2 * len(_ticks(0, total)):] + out[:-2 * len(_ticks(0, total))], label=label)


def lines(series, low_x, high_x, label="", unit=""):
    """series: name -> [(x, y, tip, doc, at)]; three in colour at most."""
    ys = [p[1] for s in series.values() for p in s]
    low, high, left, h = min(ys), max(ys), 50, 260
    pad = (high - low) * 0.05 or 0.1
    low, high = low - pad, high + pad
    X, Y = lambda v: left + (WIDTH - left - 20) * (v - low_x) / ((high_x - low_x) or 1), lambda v: 30 + (h - 30) * (high - v) / (high - low)
    out = _legend([(f"s{i + 1}" if i < 3 else "s0", k) for i, k in enumerate(series)], 14)
    for t in _ticks(low, high):
        out += [_line(left, Y(t), WIDTH - 20, Y(t)), _t(left - 6, Y(t) + 4, num(t), "soft", "end", 12)]
    for i, s in reversed(list(enumerate(series.values()))):
        cls = f"s{i + 1}" if i < 3 else "s0"
        out.append(f'<polyline fill="none" class="l {cls}" stroke="{FILL[cls]}" stroke-width="2" stroke-linejoin="round" points="{" ".join(f"{X(p[0]):.1f},{Y(p[1]):.1f}" for p in s)}"/>')
        out += [_mark(p[2], f'<circle cx="{X(p[0]):.1f}" cy="{Y(p[1]):.1f}" r="4" class="{cls}" fill="{FILL[cls]}" stroke="{SURFACE}" stroke-width="1.5"/>', p[3], p[4]) for p in s]
    return _svg(h + 24, [*out, _t(left, h + 16, unit, "soft", size=12)], label=label)


def lanes(rows, spec, label=""):
    """Several measures of the same units one above the other, each with its own scale from zero."""
    left, high, gap = 230, 40, 18
    room, out = WIDTH - left - 10, []
    for k, (name, get) in enumerate(spec):
        y, v = 8 + k * (high + gap), [get(r) for r in rows]
        top = max(v) or 1
        out += [_t(0, y + 16, cut(name, left - 10)), _t(0, y + 32, f"0-დან {num(top)}-მდე", "soft", size=12), _line(left, y + high, left + room, y + high, "rule2")]
        for r, x in zip(rows, v):
            a, w = left + room * r["position"], room * r["share_of_text"]
            out.append(_mark(f"{r['title']}: {name}, {num(x)}", f'<rect x="{a:.1f}" y="{y}" width="{w:.1f}" height="{high}" fill="transparent"/><rect x="{a + 1:.1f}" y="{y + high * (1 - x / top):.1f}" width="{max(1.0, w - 2):.1f}" height="{high * x / top:.1f}" class="s1" fill="{FILL["s1"]}"/>', r.get("document"), r["start"]))
    y = 8 + len(spec) * (high + gap)
    out += [_t(left + room * (r["position"] + r["share_of_text"] / 2), y + 4, cut(r["title"], room * r["share_of_text"] - 4), "soft", "middle", 12) for r in rows if room * r["share_of_text"] > 14]
    return _svg(y + 14, out, label=label)


def chart_map(points, label=""):
    """points: lon, lat, size, name, tip. Degrees only: no border or coast is drawn, since borders changed and no historical map is stored."""
    lon, lat = [p[0] for p in points], [p[1] for p in points]
    mid = (max(lat) + min(lat)) / 2
    f = cos(radians(mid))
    w, h = max((max(lon) - min(lon)) * f, 0.5), max(max(lat) - min(lat), 0.3)
    k = min((WIDTH - 200) / w, 380 / h)
    cx, cy, high = (max(lon) + min(lon)) / 2, mid, h * k + 90
    at = lambda a, b: (WIDTH / 2 + (a - cx) * f * k, high / 2 - (b - cy) * k)
    half, tall, out = (WIDTH / 2 - 30) / k / f, (high / 2 - 20) / k, []
    for t in _ticks(cx - half, cx + half, 5):
        x, _ = at(t, cy)
        out += [_line(x, 6, x, high - 18), _t(x, high - 4, f"{num(float(t))}° აღმ.", "soft", "middle", 12)]
    for t in _ticks(cy - tall, cy + tall, 4):
        _, y = at(cx, t)
        out += [_line(30, y, WIDTH - 10, y), _t(0, y + 4, f"{num(float(t))}°", "soft", size=12)]
    most = max(p[2] for p in points) or 1
    for a, b, size, name, tip in sorted(points, key=lambda p: -p[2]):
        (x, y), q = at(a, b), 4 + 14 * sqrt(size / most)
        out.append(_mark(tip, f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{q:.1f}" class="s1" fill="{FILL["s1"]}" fill-opacity="0.75" stroke="{SURFACE}" stroke-width="2"/>' + _t(x + q + 4, y + 4, cut(name, 140))))
    return _svg(high, out, label=label)


# ---------- which picture belongs to which analysis ----------

def _top(rows, n):
    return rows[:n], f"{len(rows)}-დან ნაჩვენებია {n}. " if len(rows) > n else ""


def _words(r):
    rows, cut_ = _top(r["words"], 25)
    yield "frequent", "ყველაზე ხშირი სიტყვები", cut_ + "სვეტი აჩვენებს, რამდენჯერ გვხვდება ფორმა ყოველ 10 000 სიტყვაზე. ხშირი სიტყვები უმეტესად კავშირები და ნაცვალსახელებია.", "words", bars([(x["word"], x["per_10k"], f"{x['word']}: {num(x['count'])}-ჯერ, {num(x['per_10k'])} ყოველ 10 000 სიტყვაზე", None, None) for x in rows], unit="ყოველ 10 000 სიტყვაზე")


def _names(rows, key="title"):
    """Titles that occur twice get the number of the document."""
    n = Counter(x[key] for x in rows)
    return [{**x, key: f"№{x['document']} {x[key]}" if n[x[key]] > 1 else x[key]} for x in rows]


def _word(r):
    rows = _names(r["by_text"])
    if len(rows) > 1:
        some, cut_ = _top(sorted(rows, key=lambda x: -x["per_10k"]), 30)
        yield "by_text", f"„{r['facts'].get('word', '')}“ ტექსტების მიხედვით", cut_ + "სიხშირე ყოველ 10 000 სიტყვაზეა გადათვლილი, რადგან ტექსტების სიგრძე განსხვავებულია. მოკლე ტექსტში ერთი ხმარებაც მაღალ სვეტს იძლევა.", "by_text", bars(
            [(x["title"], x["per_10k"], f"{x['title']}: {x['count']}-ჯერ {num(x['words'])} სიტყვაში", x["document"], None) for x in some], unit="ყოველ 10 000 სიტყვაზე")
        groups = defaultdict(lambda: [0, 0, 0])
        for x in rows:
            g = groups[x.get("period") or "?"]
            g[0], g[1], g[2] = g[0] + x["count"], g[1] + x["words"], g[2] + 1
        if len(groups) > 1:
            yield "by_period", "ენის პერიოდების მიხედვით", "ერთი პერიოდის ყველა ტექსტი შეერთებულია. სხვაობა შეიძლება ჟანრიდან ან ერთი დიდი ტექსტიდანაც მოდიოდეს.", "by_text", bars(
                [(f"{labels.value(g)} ({n} ტექსტი)", 10000 * c / w if w else 0, f"{labels.value(g)}: {num(c)}-ჯერ {num(w)} სიტყვაში", None, None) for g in ("old", "middle", "new", "modern", "?") if g in groups for c, w, n in [groups[g]]], unit="ყოველ 10 000 სიტყვაზე")
    some = sorted((x for x in rows if x["places"]), key=lambda x: -x["count"])[:12]
    if some:
        yield "places", "სად დგას ტექსტში", "თითო ხაზი ერთი ხმარებაა. ხაზზე დაჭერა ამ ადგილს ხსნის. ყველა ზოლი ტექსტის დასაწყისიდან ბოლომდეა, ამიტომ მოკლე და გრძელი ტექსტი ერთნაირი სიგრძისაა.", "by_text", strips(
            [(x["title"], r["lengths"].get(x["document"]) or max(x["places"]) * 1.02, [(p, f"{x['title']}, ადგილი {num(p)}", x["document"], p, "s1") for p in x["places"][:2000]]) for x in some])


def _lexis(r):
    rows = [x for x in _names(r["texts"]) if x.get("mattr") is not None]
    some, cut_ = _top(sorted(rows, key=lambda x: -x["mattr"]), 40)
    if some:
        yield "mattr", "ლექსიკის მრავალფეროვნება", cut_ + f"სხვადასხვა სიტყვის საშუალო წილი {r['facts'].get('window', '')}-სიტყვიან ფანჯარაში. ამ საზომით სხვადასხვა სიგრძის ტექსტები შედარებადია. ღერძი ნულიდან არ იწყება.", "texts", intervals(
            [(x["title"], x["mattr"], x["mattr"], x["mattr"], f"{x['title']}: {num(x['mattr'])}, {num(x['words'])} სიტყვა", "s1") for x in some], zero=False)


def _phrases(r):
    rows, cut_ = _top(r["phrases"], 25)
    yield "phrases", "განმეორებული ფრაზები", cut_ + "სვეტი ფრაზის ხმარებათა რაოდენობაა.", "phrases", bars([(x["phrase"], x["count"], f"{x['phrase']}: {x['count']}-ჯერ", None, None) for x in rows], left=300)


VERSE = {"high": ("მაღალი შაირი", "s1"), "low": ("დაბალი შაირი", "s2"), "mixed": ("შერეული", "s3"), "other": ("სხვა", "s0")}


def _verse(r):
    rows, per = r["stanzas"], 60
    w = WIDTH / per
    cells = "".join(f'<rect class="{VERSE[x["kind"]][1]}" x="{_n(i % per * w)}" y="{26 + i // per * 15}" width="{_n(w - 1.5)}" height="12" fill="{FILL[VERSE[x["kind"]][1]]}" data-doc="{x["document"]}" data-at="{x["start"]}" data-tip="{escape(f"სტროფი {x['number']}: {VERSE[x['kind']][0]}, რითმა {x['rhyme'] or 'ვერ მოიძებნა'}")}"/>' for i, x in enumerate(rows))
    key, at = "", 0
    for k in dict.fromkeys(x["kind"] for x in rows):
        name, c = VERSE[k]
        key += f'<rect class="{c}" x="{at}" y="3" width="12" height="12" fill="{FILL[c]}"/><text x="{at + 18}" y="14" fill="{INK}">{name}</text>'
        at += 40 + int(_wide(name))
    h = 30 + ceil(len(rows) / per) * 15
    yield "stanzas", "სტროფები რიგის მიხედვით", "ყოველი უჯრა ერთი სტროფია, ტექსტის რიგით, მარცხნიდან მარჯვნივ. ფერი აჩვენებს, სად მთავრდება სიტყვები სტრიქონის ნახევარში: მეოთხე მარცვლის შემდეგ თუ მესამის ან მეხუთის.", "stanzas", _svg(h, [key, cells], label="სტროფები რიგის მიხედვით")


def _collocates(r):
    rows, cut_ = _top(sorted(r["collocates"], key=lambda x: -x["log_dice"]), 25)
    yield "collocates", f"„{r['facts'].get('word', '')}“ და მისი მეზობლები", cut_ + "logDice აჩვენებს, რამდენად ხშირად დგას ორი სიტყვა ერთად მათი საერთო სიხშირის ფონზე. უმაღლესი შესაძლო მნიშვნელობა 14-ია.", "collocates", bars(
        [(x["word"], max(0, x["log_dice"]), f"{x['word']}: ერთად {x['together']}, მოსალოდნელი {num(x['expected'])}", None, None) for x in rows], unit="logDice")


def _keywords(r):
    rows, cut_ = _top(r["keywords"], 30)
    f = r["facts"]
    yield "keywords", f"რით გამოირჩევა: {f.get('target', '')}", cut_ + "წერტილი აჩვენებს, რამდენით მეტია სიტყვა ყოველ 10 000-ზე ამ ჯგუფში, ხაზი კი 95-პროცენტიან შუალედს ტექსტების შემთხვევითი ამოღებით. ლურჯი: სხვაობა მაშინაც რჩება, როცა ტესტი ყველა შემოწმებულ სიტყვას ითვალისწინებს (გასწორებული p 0,05-ზე ნაკლებია).", "keywords", intervals(
        [(x["word"], x["difference"], x["low"] if x["low"] is not None else x["difference"], x["high"] if x["high"] is not None else x["difference"], f"{x['word']}: {num(x['target_per_10k'])} და {num(x['comparison_per_10k'])}; p გასწორებული {num(x.get('p_adjusted'))}", "s1" if x.get("p_adjusted") is not None and x["p_adjusted"] < 0.05 else "s0") for x in rows], unit="სხვაობა ყოველ 10 000 სიტყვაზე")


def _style(r):
    rows = r["texts"]
    who = lambda x: (x.get("labels") or {}).get("author") or (x.get("labels") or {}).get("period")
    if len(rows) > 2 and all(x.get("x") is not None for x in rows):
        yield "map", "ტექსტების რუკა", "ახლოს მდგომი წერტილები ხშირი სიტყვების ხმარებით ჰგავს ერთმანეთს. ორ განზომილებაში მხოლოდ სხვაობის ნაწილი ეტევა, ამიტომ ზუსტი მანძილები ცხრილშია. ფერი სამ ყველაზე მრავალრიცხოვან ავტორს აქვს.", "texts", scatter(
            [(x["x"], x["y"], who(x), x["title"], f"{x['title']}, {who(x) or 'ავტორი უცნობია'}, {num(x['words'])} სიტყვა", x["document"]) for x in rows])
    if r["facts"].get("tree"):
        yield "tree", "ტექსტების ხე", "რაც უფრო მარცხნივ ერთდება ორი ტოტი, მით უფრო ჰგავს ტექსტები ერთმანეთს. ხე ყოველთვის იხატება, ამიტომ ჯგუფს მხოლოდ მაშინ ენდეთ, როცა „მდგრადი ჯგუფების“ ცხრილშიც არის.", "stable_groups", tree(
            r["facts"]["tree"], {x["document"]: (f"{x['title']}, {who(x)}" if who(x) else x["title"], f"{x['title']}, {who(x) or 'ავტორი უცნობია'}") for x in rows})


def _authorship(r):
    best = defaultdict(list)
    for x in r["scores"]:
        best[x["author"]].append(x)
    f = r["facts"]
    rows = sorted(((a, sum(x["share_of_rounds_won"] for x in v) / len(v), v) for a, v in best.items()), key=lambda x: -x[1])[:15]
    yield "scores", "რომელი ავტორის ტექსტებია უახლოესი", f"მოგებული რაუნდების წილი, საშუალო {len(f.get('features') or [1])} ნიშნების ნაკრებზე. ეს ალბათობა არ არის. უახლოესი ვიღაც ყოველთვის არის, თუნდაც ნამდვილი ავტორი სიაში არ იყოს.", "scores", bars(
        [(a, v, f"{a}: " + "; ".join(f"{x['features']} {num(x['share_of_rounds_won'])}" for x in xs), None, None) for a, v, xs in rows], unit="წილი 0-დან 1-მდე")
    if r.get("evidence"):
        yield "evidence", "ტექსტის დამაახლოებელი სიტყვები", "ნიშნები, რომლებიც საკამათო ტექსტს კანდიდატთან აახლოებს და სხვებს აშორებს. შეამოწმეთ თვითონ ტექსტში.", "evidence", bars(
            [(x["feature"], x["gain"], f"{x['feature']}: ტექსტში {num(x['disputed_percent'])}%, კანდიდატთან {num(x['candidate_percent'])}%, სხვებთან {num(x['others_percent'])}%", None, None) for x in r["evidence"]])


def _rolling(r):
    rows = r.get("windows") or []
    if not rows or not isinstance(rows[0].get("distances"), dict):
        return
    near = [a for a, _ in Counter(x["nearest"] for x in rows).most_common()]
    names = list(dict.fromkeys([*near, *sorted(rows[0]["distances"], key=lambda a: sum(x["distances"][a] for x in rows))]))[:4]
    yield "rolling", "მანძილი ავტორებამდე ტექსტის გასწვრივ", "ხაზი რაც უფრო დაბლაა, მით უფრო ახლოა მონაკვეთი ამ ავტორთან. მეზობელი მონაკვეთები ერთმანეთს ფარავს. ნახტომი შეიძლება თემის ან მოსაუბრის ცვლილებასაც ნიშნავდეს.", "windows", lines(
        {a: [(x["start"], x["distances"][a], f"{a}: {num(x['distances'][a])}", None, x["start"]) for x in rows] for a in names}, rows[0]["start"], rows[-1]["start"], unit="ადგილი ტექსტში")


def _speech(r):
    if r.get("verbs"):
        rows, cut_ = _top(r["verbs"], 20)
        yield "verbs", "როგორ შემოჰყავს ავტორს მეტყველება", cut_ + "თქმის ზმნები რეპლიკებთან. დაითვალა მხოლოდ ტირით ან ბრჭყალით ნიშნიანი მეტყველება.", "verbs", bars([(x["verb"], x["turns"], f"{x['verb']}: {x['turns']} რეპლიკა", None, None) for x in rows])


LANES = (("პირდაპირი მეტყველების წილი", "speech_share", False), ("წინადადების საშუალო სიგრძე", "sentence_length", False), ("დროის გამოთქმა, 1000 სიტყვაზე", "time", True), ("მოგონება, 1000 სიტყვაზე", "looking_back", True), ("პირველი პირი, 1000 სიტყვაზე", "first_person", True))


def _narrative(r):
    get = lambda key, rate: (lambda x: (1000 * x[key] / x["narrator_words"] if x["narrator_words"] else 0) if rate else x[key])
    yield "lanes", "თხრობის რუკა", "სვეტის სიგანე ნაწილის სიგრძეა. თითოეულ ზოლს თავისი მასშტაბი აქვს. ნიშნები მთხრობლის სიტყვებშია დათვლილი, რეპლიკების გარეთ. ეს საკითხავი ადგილებია და არა თხრობის ტექნიკის დადგენა.", "units", lanes([{**x, "title": str(x["title"])} for x in r["units"]], [(n, get(k, q)) for n, k, q in LANES])


def _divisions(r):
    places = [(x["start"], f"სათაური: {x['heading']}", None, x["start"], "s2") for x in r["headings"]] + [(x["start"], f"შეთავაზებული საზღვარი, ქულა {num(x['score'])}", None, x["start"], "s1") for x in r["proposed"]]
    if places:
        end = next(iter(r["lengths"].values()), max(p[0] for p in places) * 1.03)
        yield "borders", "სათაურები და სავარაუდო საზღვრები", "ზედა ზოლი ტექსტის საკუთარი სათაურებია, ქვედა პროგრამის ვარაუდი. შემოწმებისას ვარაუდის მხოლოდ მესამედი დაემთხვა ავტორისეულ თავს.", "proposed", strips(
            [(n, end, [p for p in places if p[4] == c]) for n, c in (("სათაურები", "s2"), ("ვარაუდი", "s1")) if any(p[4] == c for p in places)])


def _grammar(r):
    rows = [x for x in r["grammar"] if x["feature"] == "part of speech"]
    if rows:
        yield "upos", "მეტყველების ნაწილები", "წაკითხული სიტყვების წილები. წაუკითხავი სიტყვები აქ არ შედის და შემთხვევითი ნიმუში არ არის.", "grammar", bars([(x["value"], x["share_of_feature"], f"{x['value']}: {num(x['count'])}", None, None) for x in rows])


def _characters(r):
    rows, cut_ = _top(r["characters"], 20)
    names = [str(x) for x in r["facts"].get("unit_titles") or range(1, len(rows[0]["by_unit"]) + 1)]
    yield "appearances", "სად ჩნდება პერსონაჟი", cut_ + "რაც უფრო მკვეთრია ლურჯი, მით მეტია ხსენება. ნაცრისფერ უჯრაში არც ერთი არ არის. დათვლილია სახელები და წოდებები, ნაცვალსახელები არა.", "characters", heat(
        [x["character"] for x in rows], names, [x["by_unit"] for x in rows], lambda i, j: f"{rows[i]['character']}, {names[j]}: {rows[i]['by_unit'][j]} ხსენება")


def _network(r):
    first = r["characters"][0]["unit"]
    pairs, people = [x for x in r["pairs"] if x["unit"] == first], [x for x in r["characters"] if x["unit"] == first]
    yield "network", "ვინ ჩნდება ერთად", "სქელი ხაზი ხშირ ერთად ხსენებას ნიშნავს. ლურჯი: შემთხვევითზე მეტი (p 0,05-მდე), ნაცრისფერი: შემთხვევითისგან ვერ ვარჩევთ. წრის ზომა ხსენებების რაოდენობაა. ერთად ხსენება მეგობრობას ან კავშირს არ ნიშნავს.", "pairs", graph(
        {x["character"]: (x["mentions"], f"{x['character']}: {x['mentions']} ხსენება", None) for x in people}, [(*x["pair"], x["together"], f"{' და '.join(x['pair'])}: ერთად {x['together']}, მოსალოდნელი {num(x['expected'])}, p {num(x['p'])}", "s1" if x["p"] is not None and x["p"] <= 0.05 else "rule2") for x in pairs])
    if r.get("over_time"):
        rows = sorted(r["over_time"], key=lambda x: -sum(x["by_slice"]))[:15]
        names = [str(x) for x in (r["facts"].get("slices") or {}).get("titles") or range(1, len(rows[0]["by_slice"]) + 1)]
        yield "over_time", "წყვილები ტექსტის გასწვრივ", "რამდენ მონაკვეთში დგას წყვილი ერთად ტექსტის თითოეულ ნაწილში.", "over_time", heat([" და ".join(x["pair"]) for x in rows], names, [x["by_slice"] for x in rows], lambda i, j: f"{' და '.join(rows[i]['pair'])}, {names[j]}: {rows[i]['by_slice'][j]}", left=210)


def _themes(r):
    rows = [x for x in r["entries"] if x["kind"] != "place"]
    if rows:
        yield "entries", "თემების სიტყვები", "სიის სიტყვების სიხშირე ყოველ 10 000 სიტყვაზე. გრძელ სიას მეტი შანსი აქვს, ამიტომ თემები ერთმანეთს პირდაპირ ნუ შეადარებთ: შეადარეთ ტექსტები ერთი თემის შიგნით.", "entries", bars([(x["entry"], x["per_10k"], f"{x['entry']}: {num(x['count'])}-ჯერ", None, None) for x in rows], unit="ყოველ 10 000 სიტყვაზე")
    if len(groups := list(dict.fromkeys(x["group"] for x in r.get("by_group") or []))) > 1:
        order = [g for g in ("old", "middle", "new", "modern") if g in groups] + [g for g in groups if g not in ("old", "middle", "new", "modern")]
        rows = [x for e in dict.fromkeys(x["entry"] for x in r["by_group"]) for g in order for x in r["by_group"] if x["entry"] == e and x["group"] == g][:60]
        yield "by_group", "თემები ჯგუფების მიხედვით", "საშუალო ტექსტებზე, 95-პროცენტიანი შუალედით. ყოველი ტექსტი ერთ ხმას იძლევა, რომ გრძელმა ტექსტმა სურათი არ გადაწონოს. ჟანრის სხვაობა აქ არ არის გამორიცხული.", "by_group", intervals(
            [(f"{x['entry']}, {labels.value(x['group'])}", x["mean_per_10k"], x["mean_low"] if x["mean_low"] is not None else x["mean_per_10k"], x["mean_high"] if x["mean_high"] is not None else x["mean_per_10k"], f"{x['entry']}, {labels.value(x['group'])}: საშუალო {num(x['mean_per_10k'])}, {x['texts_with_it']} ტექსტში {x['texts']}-დან", "s1") for x in rows], unit="ყოველ 10 000 სიტყვაზე")
    if part := r.get("by_part"):
        names, n = [x["entry"] for x in part], len(part[0]["per_10k"])
        yield "by_part", "თემები ტექსტის გასწვრივ", "სიის სიტყვების სიხშირე ტექსტის თითოეულ ნაწილში, ყოველ 10 000 სიტყვაზე. ნაწილები დანომრილია დასაწყისიდან.", "by_part", heat(names, list(range(1, n + 1)), [x["per_10k"] for x in part], lambda i, j: f"{names[i]}, ნაწილი {j + 1}: {part[i]['counts'][j]}-ჯერ")
    if points := [(*x["at"], x["count"], x["entry"], f"{x['entry']}: {num(x['count'])}-ჯერ. {x.get('uncertainty') or ''}") for x in r["entries"] if x.get("at") and x["count"]]:
        yield "places", "ნახსენები ადგილები", "წრის ზომა ხსენებების რაოდენობაა. მდებარეობა სიის შემდგენელმა ჩაწერა. საზღვრები და ნაპირები განზრახ არ არის დახატული: ისტორიული რუკა ბაზაში არ გვაქვს.", "entries", chart_map(points)


def _topics(r):
    rows = r["topics"]
    yield "topics", "სიტყვების ჯგუფების წილი", "რა ნაწილს იკავებს თითოეული ჯგუფი. წარწერა ჯგუფის პირველი სამი სიტყვაა და არა თემის სახელი. „სუსტ“ ჯგუფებს ნუ განმარტავთ.", "topics", bars([(f"{x['topic']}. {', '.join(x['words'][:3])}", x["share"], f"{', '.join(x['words'])}. {labels.value(x['remark'])}", None, None) for x in rows], left=270)
    groups = list(dict.fromkeys(x["group"] for x in r.get("by_group") or []))
    if len(groups) > 1:
        v = {(x["topic"], x["group"]): x["mean_share"] for x in r["by_group"]}
        yield "by_group", "სად გვხვდება თითოეული ჯგუფი", "საშუალო წილი ტექსტების ჯგუფებში. პერიოდებს შორის სხვაობას ხშირად მართლწერა ქმნის.", "by_group", heat([f"{x['topic']}. {', '.join(x['words'][:3])}" for x in rows], [labels.value(g) for g in groups], [[v.get((x["topic"], g), 0) for g in groups] for x in rows], lambda i, j: f"{', '.join(rows[i]['words'][:5])}; {labels.value(groups[j])}: {num(v.get((rows[i]['topic'], groups[j]), 0))}", left=270)


def _between(rows, weight, what, note, table):
    """Texts and the ties between them, the strongest 25."""
    some, cut_ = _top(sorted(rows, key=lambda x: -x[weight]), 25)
    nodes, name = {}, {}
    for x in some:
        for k in ("", "other_"):
            d = x[f"{k}document"]
            name.setdefault(d, x[f"{k}title"] if x[f"{k}title"] not in name.values() else f"{x[f'{k}title']} ({d})")
            n, *_ = nodes.get(name[d], (0,))
            nodes[name[d]] = (n + x[weight], name[d], d)
    if len(nodes) > 1:
        yield "network", what, cut_ + note, table, graph(nodes, [(name[x["document"]], name[x["other_document"]], x[weight], f"{x['title']} და {x['other_title']}: {num(x[weight])}", "s1") for x in some])


def _reuse(r):
    yield from _between(r["texts"], "shared_words", "რომელ ტექსტებს აქვს საერთო ადგილები", "სქელი ხაზი მეტ საერთო სიტყვას ნიშნავს. ხაზი არ ამბობს, ვინ ვისგან აიღო: წყარო შეიძლება მესამე ტექსტი ან ბიბლია იყოს.", "texts")


def _likeness(r):
    yield from _between([x for x in r["texts"] if x["likeness"] > 0], "likeness", "ლექსიკით ახლო ტექსტები", "სქელი ხაზი მეტ მსგავსებას ნიშნავს. ერთი პერიოდისა და ჟანრის ტექსტები ყოველთვის ჰგავს ერთმანეთს. ეს სესხებას არ ამტკიცებს.", "texts")


def _collation(r):
    rows = [x for x in r["classes"] if x["class"] != "reference"]
    if rows:
        yield "classes", "სხვაობის სახეები", "რამდენი წაკითხვაა თითოეულ კლასში. კლასს ასოები განსაზღვრავს და არა მნიშვნელობა.", "classes", bars([(labels.value(x["class"]), x["readings"], f"{labels.value(x['class'])}: {x['readings']}", None, None) for x in rows])
    by = defaultdict(list)
    for e in r["entries"]:
        first = e["readings"][0]
        for x in e["readings"][1:]:
            for w, (a, b) in x["places"].items():
                by[w].append((a, f"{first['text'] or '(არ არის)'} / {x['text'] or '(არ არის)'}: {labels.value(x['class'])}", next(q["document"] for q in r["witnesses"] if q["siglum"] == w), a, "s2" if x["class"] not in ("orthographic", "unclassified") else "s0"))
    if by:
        yield "along", "სად განსხვავდებიან", "თითო ხაზი ერთი განსხვავებაა მოწმის ტექსტში. ნაცრისფერი მხოლოდ მართლწერაა, ფერადი ფორმის, სიტყვის ან რიგის სხვაობა.", "entries", strips([(w, r["lengths"].get(ps[0][2]) or max(p[0] for p in ps) * 1.02, sorted(ps)) for w, ps in sorted(by.items())], left=60)


DRAW = {"words": (_words, "words"), "word": (_word, "by_text"), "lexis": (_lexis, "texts"), "phrases": (_phrases, "phrases"), "verse": (_verse, "stanzas"), "collocates": (_collocates, "collocates"), "keywords": (_keywords, "keywords"), "style": (_style, "texts"), "authorship": (_authorship, "scores"), "rolling": (_rolling, "windows"), "speech": (_speech, "verbs"),
        "narrative": (_narrative, "units"), "divisions": (_divisions, None), "grammar": (_grammar, "grammar"), "characters": (_characters, "characters"), "network": (_network, "characters"), "themes": (_themes, "entries"), "topics": (_topics, "topics"), "reuse": (_reuse, "texts"), "likeness": (_likeness, "texts"), "collation": (_collation, "entries")}


def figures(code: str, results: dict, lengths: dict | None = None) -> list[Figure]:
    """All pictures of a finished run. lengths: characters of each document. names and kinship have none: they are lists to choose from."""
    draw, needs = DRAW.get(code, (None, None))
    if draw is None or (needs and not results.get(needs)):
        return []
    return [Figure(i, title, note, table, svg.replace('aria-label=""', f'aria-label="{escape(title, quote=True)}"', 1)) for i, title, note, table, svg in draw({**results, "lengths": lengths or {}})]


def geojson(results: dict) -> dict:
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": x["at"]}, "properties": {k: x.get(k) for k in ("entry", "count", "per_10k", "uncertainty", "source")}} for x in results.get("entries") or [] if x.get("at")]}


def graphml(results: dict) -> bytes:
    """The ties of a 'network', 'reuse' or 'likeness' run."""
    g = nx.Graph()
    if "over_time" in results:
        for x in results["characters"]:
            if x["unit"] == results["characters"][0]["unit"]:
                g.add_node(x["character"], mentions=x["mentions"])
        for x in results["pairs"]:
            if x["unit"] == results["characters"][0]["unit"]:
                g.add_edge(*x["pair"], **{k: x[k] for k in ("together", "expected", "p") if x[k] is not None})
    else:
        for x in results["texts"]:
            for k in ("", "other_"):
                g.add_node(x[f"{k}document"], title=x[f"{k}title"])
            g.add_edge(x["document"], x["other_document"], **{k: v for k, v in x.items() if isinstance(v, (int, float)) and "document" not in k})
    return "\n".join(nx.generate_graphml(g)).encode("utf-8")
