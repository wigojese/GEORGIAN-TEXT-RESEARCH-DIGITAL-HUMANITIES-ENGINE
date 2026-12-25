"""Word by word comparison of two or more witnesses of one text.

No witness is the base. The most alike witnesses are aligned first and the others are added one by one; the result does not depend on the order in which they are named.
A place of variation shows who reads what. The readings are compared with the one that most witnesses have; this is a point of reference, not the better reading.
"""
import bisect
import re
from collections import Counter

from ..themes.reuse import folder

GAP, OPEN, OTHER = -0.4, -0.4, -0.9    # price of a skipped word, of beginning to skip, of setting two unlike words side by side
LARGEST = 1_500_000                    # cells of one table; a longer stretch without a common word is left open
LACUNA = 30                            # words missing in a row from which on it is a gap of the witness and not a variant
FAR = 40                               # words within which moved words are looked for
SPELLING = ("orthographic", "abbreviation", "punctuation")
ABBREVIATED = re.compile("[~\u0483\u0305\u035e\u0360]")


def _distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def _common(a: str, b: str) -> int:
    """Length of the longest piece that two words share."""
    best, row = 0, [0] * (len(b) + 1)
    for x in a:
        row = [0] + [row[j] + 1 if x == y else 0 for j, y in enumerate(b)]
        best = max(best, *row)
    return best


class _Compare:
    def __init__(self):
        self.fold, self.known, self.score = folder(), {}, {}

    def key(self, form: str) -> str:
        """The word without differences of spelling: old letters, უ or ვ before a vowel, doubled letters, hyphens, word division."""
        if form not in self.known:
            k = re.sub("უ(?=[აეიო])", "ვ", self.fold(re.sub(r"[\s\-\u2010-\u2015]", "", form)))
            self.known[form] = re.sub(r"(.)\1", r"\1", k)
        return self.known[form]

    def fit(self, a: str, b: str) -> float:
        if a == b:
            return 2.0 if len(a) > 2 else 1.2
        pair = (a, b) if a < b else (b, a)
        if pair not in self.score:
            like = 1 - _distance(a, b) / max(len(a), len(b), 1)
            self.score[pair] = 2 * like - 0.4 if like >= 0.5 else OTHER
        return self.score[pair]

    def kind(self, text: str, other: str) -> str:
        """How a reading differs from another, as far as the letters show it."""
        if not text or not other:
            return "absent_here" if not text else "present_here"
        a, b = self.key(text), self.key(other)
        if a == b:
            return "orthographic"
        for short, long in ((text, other), (other, text)):
            if ABBREVIATED.search(short) and not ABBREVIATED.search(long):
                rest = iter(self.key(long))
                if all(c in rest for c in self.key(ABBREVIATED.sub("", short))):
                    return "abbreviation"
        x, y = text.split(), other.split()
        if len(x) != len(y):
            return "lexical"
        if len(x) > 1:
            kinds = [self.kind(p, q) for p, q in zip(x, y)]
            return next(k for k in ("lexical", "unclassified", "morphological", "abbreviation", "orthographic") if k in kinds)
        if max(len(a), len(b)) <= 3:
            return "unclassified"                      # too short to tell another form from another word
        return "morphological" if _common(a, b) >= max(3, min(len(a), len(b)) / 2) else "lexical"


def _table(cols: list[set], words: list[str], c: _Compare) -> list[tuple]:
    """Best alignment of a short stretch: pairs (column or None, word or None)."""
    n, m = len(cols), len(words)
    low = float("-inf")
    pair, up, left = [0.0] + [low] * m, [low] * (m + 1), [low] + [OPEN + GAP * j for j in range(1, m + 1)]
    back = []                                          # for each cell: where each of the three states came from
    for i in range(1, n + 1):
        p2, u2, l2, b2 = [low] * (m + 1), [low] * (m + 1), [low] * (m + 1), [(0, 0, 0)] * (m + 1)
        u2[0], b2[0] = OPEN + GAP * i, (0, 1 if i > 1 else 0, 0)
        for j in range(1, m + 1):
            prev = (pair[j - 1], up[j - 1], left[j - 1])
            k = max((0, 1, 2), key=lambda s: prev[s])
            p2[j] = prev[k] + max(c.fit(f, words[j - 1]) for f in cols[i - 1])
            above = (pair[j] + OPEN, up[j], left[j] + OPEN)
            ku = max((1, 0, 2), key=lambda s: above[s])
            u2[j] = above[ku] + GAP
            beside = (p2[j - 1] + OPEN, u2[j - 1] + OPEN, l2[j - 1])
            kl = max((2, 0, 1), key=lambda s: beside[s])
            l2[j] = beside[kl] + GAP
            b2[j] = (k, ku, kl)
        back.append(b2)
        pair, up, left = p2, u2, l2
    ends = (pair[m], up[m], left[m])
    s, i, j, out = max((0, 1, 2), key=lambda s: ends[s]), n, m, []
    while i or j:
        if not i:
            s = 2
        elif not j:
            s = 1
        came = back[i - 1][j][s] if i else 2
        if s == 0:
            i, j = i - 1, j - 1
            out.append((i, j))
        elif s == 1:
            i -= 1
            out.append((i, None))
        else:
            j -= 1
            out.append((None, j))
        s = came
    return out[::-1]


def _rising(pairs: list[tuple]) -> list[tuple]:
    """The longest run of pairs that rises on both sides."""
    tails, at, before = [], [], [None] * len(pairs)
    for k, (_, j) in enumerate(pairs):
        p = bisect.bisect_left(tails, j)
        before[k] = at[p - 1] if p else None
        if p == len(tails):
            tails.append(j)
            at.append(k)
        else:
            tails[p], at[p] = j, k
    out, k = [], at[-1] if at else None
    while k is not None:
        out.append(pairs[k])
        k = before[k]
    return out[::-1]


def _align(cols: list[set], keys: list[str], words: list[str], c: _Compare, open_places: list, n=4) -> list[tuple]:
    """Fixed points are sequences that are rare on both sides; what lies between them is aligned in a table."""
    if not cols or not words:
        return [(i, None) for i in range(len(cols))] + [(None, j) for j in range(len(words))]
    if len(cols) * len(words) <= 2500 or n == 0:
        if len(cols) * len(words) > LARGEST:
            open_places.append((len(cols), len(words)))
            return [(i, None) for i in range(len(cols))] + [(None, j) for j in range(len(words))]
        return _table(cols, words, c)
    grams = lambda s: [tuple(s[i:i + n]) for i in range(len(s) - n + 1)]
    a, b = grams(keys), grams(words)
    often_a, often_b, where = Counter(a), Counter(b), {}
    for j, g in enumerate(b):
        if often_a[g] * often_b[g] <= (4 if n > 1 else 1):  # a repeated chapter must not hide the way
            where.setdefault(g, []).insert(0, j)
    fixed = _rising([(i, j) for i, g in enumerate(a) for j in where.get(g, ()) if n > 1 or len(g[0]) > 3])
    if not fixed:
        return _align(cols, keys, words, c, open_places, n // 2)
    same = sorted({(i + d, j + d) for i, j in fixed for d in range(n)})
    out, i0, j0 = [], 0, 0
    for i, j in [*same, (len(cols), len(words))]:
        if i < i0 or j < j0:
            continue
        out += [(x if x is None else x + i0, y if y is None else y + j0) for x, y in _align(cols[i0:i], keys[i0:i], words[j0:j], c, open_places, n // 2)]
        if i < len(cols):
            out.append((i, j))
        i0, j0 = i + 1, j + 1
    return out


def _columns(witnesses: dict[str, list[str]], c: _Compare, open_places) -> list[dict]:
    keys = {s: [c.key(w) for w in ws] for s, ws in witnesses.items()}
    grams = {s: set(zip(k, k[1:], k[2:])) or {tuple(k)} for s, k in keys.items()}
    like = lambda a, b: len(grams[a] & grams[b]) / max(1, min(len(grams[a]), len(grams[b])))
    names = sorted(keys, key=lambda s: (-len(keys[s]), keys[s], s))         # a full witness goes before a fragment
    first = max(((a, b) for i, a in enumerate(names) for b in names[i + 1:]), key=lambda p: like(*p))[0]
    done, cols = [first], [{first: i} for i in range(len(keys[first]))]
    while len(done) < len(names):
        s = max((x for x in names if x not in done), key=lambda x: max(like(x, d) for d in done))
        forms = [{keys[w][i] for w, i in col.items()} for col in cols]
        usual = [Counter(keys[w][i] for w, i in sorted(col.items())).most_common(1)[0][0] for col in cols]
        cols = [({**cols[i], s: j} if j is not None else cols[i]) if i is not None else {s: j} for i, j in _align(forms, usual, keys[s], c, open_places)]
        done.append(s)
    return cols


def collate(witnesses: dict[str, list[str]]) -> dict:
    """witnesses: sign -> words. Places in the result are word numbers of each witness; "column" is a number in the joint row of all witnesses."""
    if len(witnesses) < 2 or not all(witnesses.values()):
        raise ValueError("A comparison needs at least two witnesses with words")
    c, open_places, names = _Compare(), [], list(witnesses)
    cols = _columns(witnesses, c, open_places)
    here = {s: [i for i, col in enumerate(cols) if s in col] for s in names}
    covers, gaps = {s: bytearray(len(cols)) for s in names}, []
    for s, at in here.items():
        covers[s][at[0]:at[-1] + 1] = b"\1" * (at[-1] + 1 - at[0])
        for a, b in zip(at, at[1:]):
            if b - a > LACUNA:
                covers[s][a + 1:b] = bytes(b - a - 1)
                gaps.append({"witness": s, "first": a + 1, "last": b - 1, "words": b - a - 1})
    form = lambda s, i: witnesses[s][cols[i][s]] if s in cols[i] else ""
    who = [[s for s in names if covers[s][i]] for i in range(len(cols))]
    differs = [len({form(s, i) for s in who[i]}) > 1 for i in range(len(cols))]
    absent = [frozenset(s for s in who[i] if s not in cols[i]) for i in range(len(cols))]

    def joined(a, b):                                  # the same letters, divided into words in another way
        return who[a] == who[b - 1] and any(absent[a:b]) and len({c.key("".join(form(s, i) for i in range(a, b))) for s in who[a]}) == 1
    entries, i = [], 0
    while i < len(cols):
        end = next((i + n for n in (3, 2) if i + n <= len(cols) and joined(i, i + n) and not (n == 3 and (joined(i, i + 2) or joined(i + 1, i + 3)))), None)
        if end is None:
            if not differs[i]:
                i += 1
                continue
            end = i + 1
            while absent[i] and end < len(cols) and absent[end] == absent[i] and who[end] == who[i] and not any(end + n <= len(cols) and joined(end, end + n) for n in (2, 3)):
                end += 1
        groups: dict[str, list] = {}
        for s in who[i]:
            groups.setdefault(" ".join(f for k in range(i, end) if (f := form(s, k))), []).append(s)
        order = sorted(groups, key=lambda t: (-len(groups[t]), not t, names.index(groups[t][0])))
        entries.append({"entry": len(entries) + 1, "column": i, "columns": end - i, "moved_to": None, "readings": [
            {"text": t, "class": c.kind(t, order[0]) if k else "reference", "witnesses": groups[t],
             "places": {s: [min(p), max(p) + 1] for s in groups[t] if (p := [cols[x][s] for x in range(i, end) if s in cols[x]])}} for k, t in enumerate(order)]})
        i = end
    _moved(entries, c)
    count = Counter(r["class"] for e in entries for r in e["readings"] if r["class"] != "reference")
    return {"columns": cols, "places": len(cols), "entries": entries, "gaps": gaps, "coverage": {s: [at[0], at[-1] + 1] for s, at in here.items()}, "classes": dict(count),
            "agreement": _agreement(entries, who, names, c), "not_aligned": open_places}


def _moved(entries, c):
    """Words absent in some witnesses at one place, and present in just these a little further on."""
    halves = []
    for e in entries:
        full = [r for r in e["readings"] if r["text"]]
        if len(e["readings"]) > len(full) and len({c.key(r["text"]) for r in full}) == 1:
            halves.append((e, c.key(full[0]["text"]), {s for r in full for s in r["witnesses"]}, {s for r in e["readings"] if not r["text"] for s in r["witnesses"]}))
    for k, (e, text, has, lacks) in enumerate(halves):
        if e["moved_to"] or len(text) < 4:
            continue
        for f, other, has2, lacks2 in halves[k + 1:]:
            if f["column"] - e["column"] > FAR:
                break
            if not f["moved_to"] and other == text and has2 <= lacks and has <= lacks2:
                e["moved_to"], f["moved_to"] = f["entry"], e["entry"]
                for x in (e, f):
                    for r in x["readings"]:
                        if r["class"] in ("absent_here", "present_here"):
                            r["class"] = "word_order"
                break


def _agreement(entries, who, names, c) -> list[dict]:
    """Spelling is left out, and moved words count once."""
    rows = {(a, b): {"a": a, "b": b, "words": 0, "places": 0, "agree": 0, "alone_together": 0} for i, a in enumerate(names) for b in names[i + 1:]}
    for w in who:
        for i, a in enumerate(w):
            for b in w[i + 1:]:
                rows[a, b]["words"] += 1
    for e in entries:
        if all(r["class"] in ("reference", *SPELLING) for r in e["readings"]) or (e["moved_to"] or e["entry"]) < e["entry"]:
            continue
        reads = {s: c.key(r["text"]) for r in e["readings"] for s in r["witnesses"]}
        for (a, b), row in rows.items():
            if a in reads and b in reads:
                same = reads[a] == reads[b]
                row["places"] += 1
                row["agree"] += same
                row["alone_together"] += same and len(reads) > 2 and sum(v == reads[a] for v in reads.values()) == 2
    return [{**r, "agree_share": r["agree"] / r["places"] if r["places"] else None} for r in rows.values()]
