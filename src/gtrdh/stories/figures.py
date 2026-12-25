"""Figures of a story. Each is a piece of HTML that can be read without a script; a touch only adds the exact numbers.

Positions are written in per cent, so the letters keep their size on a narrow telephone.
"""
import re
from html import escape as e

from ..charts import num
from ..runs import Refused

COLOURS = ("#c8102e", "#1b62c4", "#1a8a55", "#e08a00")          # checked for colour-blind readers, always given in this order
KIND = {"high": ("მაღალი", "#0a7f86"), "low": ("დაბალი", "#e08a00"), "mixed": ("შერეული", "#000"), "other": ("სხვა", "#000")}
WORD = re.compile("[ა-ჿ]+")


def _n(x) -> str:
    return num(x if isinstance(x, int) else round(x, 1))


def _tip(text) -> str:
    return f' data-t="{e(text, quote=True)}"'


def table(head, rows) -> str:
    cells = lambda tag, row: "".join(f"<{tag}>{e(_n(x) if isinstance(x, int | float) else str(x))}</{tag}>" for x in row)
    return f'<details><summary>ყველა რიცხვი</summary><div class="wide"><table><thead><tr>{cells("th", head)}</tr></thead><tbody>{"".join(f"<tr>{cells("td", r)}</tr>" for r in rows)}</tbody></table></div></details>'


def legend(items) -> str:
    return '<p class="legend">' + "".join(f'<span><i style="background:{c}"></i>{e(n)}</span>' for n, c in items) + "</p>"


def bars(rows, *, colour="#000", unit="") -> str:
    """rows: (name, value, chosen)"""
    top = max((r[1] for r in rows), default=0) or 1
    return '<div class="bars">' + "".join(f'<div class="bar"><span>{e(n)}</span><div><b style="width:{86 * v / top:.2f}%;background:{colour if on else "#b9b9b9"}"></b><em>{_n(v)}{unit}</em></div></div>' for n, v, on in rows) + "</div>"


def presence(rows, chapters, ends) -> str:
    """rows: (name, [place from 0 to 1], colour); chapters: [(name, from, to)]; ends: words under the two ends when there are too many chapters to name"""
    named = len(chapters) <= 8
    marks = "".join(f'<u style="left:{100 * a:.2f}%"></u>' for _, a, _ in chapters[1:]) if named else ""
    out = [f'<div class="strip"><p><b>{e(n)}</b> {len(places)}-ჯერ</p><div class="line">{marks}{"".join(f"""<i style="left:{100 * p:.2f}%;background:{c}"></i>""" for p in places)}</div></div>' for n, places, c in rows]
    scale = "".join(f'<span style="left:{100 * a:.2f}%;width:{100 * (b - a):.2f}%">{e(n)}</span>' for n, a, b in chapters) if named else f'<span style="left:0">{e(ends[0])}</span><span style="right:0;text-align:right">{e(ends[1])}</span>'
    return "".join(out) + f'<div class="scale{" named" if named else ""}">{scale}</div>'


def ties(order, count, pairs, where) -> str:
    """Names one under another; an arc joins two that stand together, the more often the thicker."""
    step, top = 38, max(pairs.values(), default=1)
    y = {n: 24 + step * i for i, n in enumerate(order)}
    arcs = []
    for (a, b), k in sorted(pairs.items(), key=lambda x: x[1]):
        r = abs(y[a] - y[b]) / 2
        grey = round(205 * (1 - k / top) ** 1.5)
        arcs.append(f'<path data-a="{e(a)}" data-b="{e(b)}" d="M196 {min(y[a], y[b])}a{min(r, 155):.1f} {r:.1f} 0 0 1 0 {2 * r:.1f}" stroke="rgb({grey},{grey},{grey})" stroke-width="{1.5 + 9 * k / top:.1f}"/>')
    names = []
    for n in order:
        near = sorted(((k, b if a == n else a) for (a, b), k in pairs.items() if n in (a, b)), reverse=True)
        said = f"{n}: " + (", ".join(f"{m} {k}" for k, m in near) or "არავისთან") + "."
        names.append(f'<g class="who" tabindex="0" role="button" data-n="{e(n)}"{_tip(said)}><rect x="0" y="{y[n] - 19}" width="206" height="38" fill="transparent"/><text x="182" y="{y[n] + 5}" text-anchor="end">{e(n)}</text><circle cx="196" cy="{y[n]}" r="5"/></g>')
    rows = sorted(((a, b, k) for (a, b), k in pairs.items()), key=lambda x: -x[2])
    return f'<svg class="ties" viewBox="0 0 360 {24 + step * len(order)}" role="group" aria-label="ვინ ვისთან ერთად არის ნახსენები">{"".join(arcs)}{"".join(names)}</svg><p class="said" aria-live="polite">შეეხეთ სახელს და გამოჩნდება, ვისთან ერთად რამდენ {e(where)} დგას.</p>' + table(("", "", "ერთად"), rows)


def nearest(texts, distances, this, group) -> str:
    """texts: {number: (title, author)}; one row for an author, or for a text when every author has one"""
    rows = {}
    for n, d in distances.items():
        rows.setdefault(texts[n][1] if group else texts[n][0], []).append((d, texts[n][0]))
    lo, hi = min(distances.values()), max(distances.values())
    at = lambda d: 2 + 96 * (d - lo) / ((hi - lo) or 1)
    own = texts[this][1] if group else None
    first = min(rows, key=lambda r: min(rows[r]))
    out = []
    for r in sorted(rows, key=lambda r: min(rows[r])):
        dots = "".join(f'<i style="left:{at(d):.2f}%"></i>' for d, _ in rows[r])
        said = f"{r}: " + "; ".join(f"{t} {num(round(d, 2))}" for d, t in sorted(rows[r])) + "." if group else f"{r}: {num(round(rows[r][0][0], 2))}."
        out.append(f'<div class="dots{" on" if r in (own, first) else ""}" tabindex="0" role="button"{_tip(said)}><span>{e(r)}</span><div>{dots}</div></div>')
    listed = sorted((d, *texts[n]) for n, d in distances.items())
    return f'<div class="near">{"".join(out)}<div class="ends"><span></span><p><span>უფრო ჰგავს</span><span>ნაკლებად ჰგავს</span></p></div></div><p class="said" aria-live="polite">ერთი წერტილი ერთი ნაწარმოებია. შეეხეთ სტრიქონს და სახელები გამოჩნდება.</p>' + table(("ნაწარმოები", "ავტორი", "მანძილი"), [(t, a, num(round(d, 2))) for d, t, a in listed])


def habits(rows, names) -> str:
    """rows: (word, (this work, the author's others, all others)) in 10,000 words"""
    top = max(max(v) for _, v in rows) or 1
    colours = ("#000", "#7b7b7b", "#cfcfcf")
    out = "".join(f'<div class="habit"><h3>{e(w)}</h3>' + "".join(f'<div><b style="width:{88 * x / top:.2f}%;background:{c}"></b><em>{_n(float(x))}</em></div>' for x, c in zip(v, colours, strict=True)) + "</div>" for w, v in rows)
    return legend(zip(names, colours, strict=True)) + f'<div class="habits">{out}</div>'


def _bold(text, other) -> str:
    known = {w[:5] for w in WORD.findall(other)}
    return re.sub("[ა-ჿ]+|[^ა-ჿ]+", lambda m: f"<b>{m[0]}</b>" if m[0][:5] in known and WORD.match(m[0]) else e(m[0]), text)


def parallels(pairs) -> str:
    """pairs: ((source, words), (source, words)); what both have is bold"""
    one = lambda x, y: f"<blockquote><p>{_bold(x[1], y[1])}</p><cite>{e(x[0])}</cite></blockquote>"
    return '<div class="pairs">' + "".join(f'<div class="pair">{one(a, b)}{one(b, a)}</div>' for a, b in pairs) + "</div>"


def quotes(items) -> str:
    """items: (place from 0 to 1, chapter, label, words)"""
    line = "".join(f'<i style="left:{100 * p:.2f}%"></i>' for p, *_ in items)
    return f'<div class="line plain">{line}</div><div class="scale"><span style="left:0">დასაწყისი</span><span style="right:0;text-align:right">დასასრული</span></div><ol class="quotes">' + "".join(f"<li><h3>{e(label)}</h3><blockquote><p>{e(words)}</p><cite>{e(chapter)}</cite></blockquote></li>" for _, chapter, label, words in items) + "</ol>"


def speech(chapters) -> str:
    """chapters: (name, words, share said aloud, sentence length)"""
    top = max(c[1] for c in chapters)
    out = "".join(f'<div class="talk"><span>{e(n)}</span><div style="width:{100 * w / top:.2f}%"><b style="width:{s:.2f}%"></b></div><em>{_n(float(s))}%</em></div>' for n, w, s, _ in chapters)
    return legend((("პერსონაჟი ლაპარაკობს", "#000"), ("მთხრობელი ყვება", "#d4d4d4"))) + out + table(("თავი", "სიტყვა", "მეტყველება, %", "წინადადება, სიტყვა"), [(n, w, float(s), float(x)) for n, w, s, x in chapters])


def rhythm(lines) -> str:
    """lines: (kind, number, [(word, syllables)])"""
    out = []
    for kind, n, words in lines:
        halves, so_far = ["", ""], 0
        for w, k in words:                                 # sixteen syllables stand in two rows of eight
            halves[so_far >= 8] += f'<span style="flex:{k} 1 0;background:{KIND[kind][1]}"><b>{e(w)}</b>{k}</span>'
            so_far += k
        out.append(f'<div class="beat"><h3>{KIND[kind][0]} შაირი, სტროფი {n}</h3>' + "".join(f"<div>{h}</div>" for h in halves) + "</div>")
    return "".join(out)


def kinds(stanzas) -> str:
    """Every stanza is a square, read like a page."""
    wide, size = 50, 7
    cells = "".join(f'<rect x="{i % wide * size}" y="{i // wide * size}" width="{size - 1}" height="{size - 1}" fill="{KIND[k][1]}"/>' for i, k in enumerate(stanzas))
    return legend([(KIND[k][0] + " შაირი", KIND[k][1]) for k in ("high", "low")]) + f'<svg viewBox="0 0 {wide * size} {-(-len(stanzas) // wide) * size}" role="img" aria-label="სტროფები რიგზე, მაღალი და დაბალი შაირი">{cells}</svg>'


def borders(shares) -> str:
    """shares: {kind: [per cent of lines with a word border after syllable 1..15]}"""
    out = ""
    for k, v in shares.items():
        cols = "".join(f'<div><em>{round(x) if x >= 60 else ""}</em><b style="height:{max(.6, x) * .9:.1f}px;background:{KIND[k][1]}"></b><span>{i}</span></div>' for i, x in enumerate(v, 1))
        out += f'<h3>{KIND[k][0]} შაირი</h3><div class="cols">{cols}</div>'
    return out + table(("მარცვლის შემდეგ", *(f"{KIND[k][0]}, %" for k in shares)), [(i + 1, *(float(v[i]) for v in shares.values())) for i in range(15)])


def along(rows, ends) -> str:
    """rows: (name, how many, [count in each of equal parts])"""
    out = ""
    for n, total, v in rows:
        top = max(v) or 1
        out += f'<h3>{e(n)}: {total} სტროფი</h3><div class="cols tight">' + "".join(f'<div><em>{x if x == top else ""}</em><b style="height:{max(1, 80 * x / top):.1f}px"></b></div>' for x in v) + "</div>"
    return out + f'<div class="scale"><span style="left:0">{e(ends[0])}</span><span style="right:0;text-align:right">{e(ends[1])}</span></div>'


def cut(text, limit, between=" / ") -> str:
    """Whole words within the length that the rights record allows; lines of verse are kept apart by a stroke."""
    text = between.join(" ".join(x.split()) for x in text.split("\n") if x.strip() and not x.strip().isdigit()).strip(" -–—")
    if len(text) <= limit:
        return text
    short = text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,/-")
    if not short:
        raise Refused("The rights record leaves no room for a quotation")
    return short + "…"
