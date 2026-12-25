"""Where a text is divided: headings the text itself has, and borders a program proposes.

The two are never mixed. A heading is part of the source; a proposed border is a guess with its reasons.
The weights come from a logistic regression on 46 works whose authors marked their chapters (validation/borders.py).
"""
import re

import numpy as np

from .speech import PARAGRAPH, TURN

WORD = re.compile(r"[ა-ჵⴀ-ⴥႠ-Ⴥ]+")
NUMBER = r"(?:[IVXLІХ]+|\d{1,3})"
HEADING = re.compile(rf"\W*(?:{NUMBER}\W*|(?:{NUMBER}[.)]?\s+)?(?:თავი|კარი|მოქმედება|სურათი|ნაწილი|წიგნი)\s+(?:{NUMBER}|პირველი|მეორე|მესამე|მეოთხე|მეხუთე|მეექვსე|მეშვიდე|მერვე|მეცხრე|მეათე|მე-?[ა-ჰ]+ე|[ა-ჵ]{{1,3}})\W*)")
TIME = re.compile(r"\W*(?:და\s|ხოლო\s)?(?:(?:ამ|იმ|ერთ|ერთს|ერთხელ|მეორე|მესამე|იმავე|ამავე|რამდენიმე|რამდენსამე|მთელი|იმა)\s+(?:დღე|დროს|ღამე|დილა|დილით|საღამო|წელ|წლის|ხანს|ხნის|კვირა|თვე|წუთ)"
                  r"|ერთხელ|გავიდა|გაიარა|გათენდა|დაღამდა|მოსაღამოვდა|დილით|დილა|საღამო|ღამე|შუადღ|შემდეგ|ბოლოს|გაზაფხულ|ზაფხულ|შემოდგომ|ზამთ|მაშინ|მას ჟამსა|შემდგომად|ვითარცა|როცა|როდესაც|მას შემდეგ|დიდი ხანი|ამასობაში)")
BACKWARD = ("ის", "იგი", "ეს", "ამ", "მან", "იმან", "მაგრამ", "და", "მას", "ასე", "მართლა", "ამას", "იმას")
STOP = frozenset("""ამას ამის ამათ ამან იმას იმის იმან იმათ მათ მისი მისს მისთვის თავის თავისი თქვენ ჩვენ ჩვენი თქვენი ჩემი შენი ჩემს შენს როგორც როგორ როცა როდესაც სადაც რომელიც რომელსაც რომლის რამდენი
 მაგრამ მხოლოდ თითქოს რადგან ვიდრე სანამ აღარ კიდევ უკვე ისევ მაინც მეტი უფრო ძალიან ყველა ყოველ ყოველი იყო იყვნენ არის იქნება ჰქონდა აქვს უნდა შეიძლება უთხრა ჰკითხა თქვა ერთი ერთმა ერთს მეორე ასეთი ისეთი
 რაღაც ვიღაც არაფერი არავინ სხვა ახლა მერე შემდეგ მაშინ თავი თითონ თვითონ თუმცა ხოლო რომელი რომელმან ესე ესრეთ ვითარცა რამეთუ რათა უკუე ამისა მისსა მისა თჳსა ჩუენ თქუენ იგინი მათი მათსა""".split())
WEIGHTS = {"overlap": 0.82, "narrator": 0.67, "vocabulary": 0.72, "length": 0.67, "time": 0.22, "deixis": 0.22}
REASONS = {"overlap": "little in common with the paragraphs before", "narrator": "the narrator speaks after a break", "vocabulary": "new vocabulary", "length": "a long paragraph", "time": "time expression", "deixis": "does not begin with a word that points back"}
CUTOFF = 1.5


def paragraphs(text: str) -> list[tuple[int, int]]:
    out = []
    for m in PARAGRAPH.finditer(text):
        s, e = m.start() + len(m[0]) - len(m[0].lstrip()), m.start() + len(m[0].rstrip())
        if s < e:
            out.append((s, e))
    return out


def headings(text: str) -> list[tuple[int, int]]:
    """Lines that hold only a chapter number or name. A line inside a paragraph counts when it opens the paragraph."""
    out = []
    for s, e in paragraphs(text):
        line = text[s:e].split("\n", 1)[0].rstrip()
        if len(line) <= 40 and HEADING.fullmatch(line) and not line.isdigit():
            out.append((s, s + len(line)))
    return out


def chapters(text: str) -> list[tuple[int, int]]:
    starts = [s for s, _ in headings(text)]
    if not starts:
        return [(0, len(text))]
    if len(WORD.findall(text[:starts[0]])) > 30:       # less is a title or a motto
        starts.insert(0, 0)
    starts[0] = 0
    return list(zip(starts, [*starts[1:], len(text)]))


def _z(x):
    x = np.asarray(x, float)
    return (x - x.mean()) / (x.std() or 1)


def signals(texts: list[str], window=150) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Signals at the start of paragraph 1, 2, ... and the number of words before each."""
    words = [WORD.findall(t) for t in texts]
    stems = [[w[:5] for w in ws if len(w) > 3 and w not in STOP] for ws in words]
    flat = [w[:5] if len(w) > 3 and w not in STOP else None for ws in words for w in ws]
    before = np.concatenate([[0], np.cumsum([len(w) for w in words])])
    similarity, overlap = [], []
    for g in range(1, len(texts)):
        a, b = ({}, {})
        for d, part in ((a, flat[max(0, before[g] - window):before[g]]), (b, flat[before[g]:before[g] + window])):
            for x in part:
                if x:
                    d[x] = d.get(x, 0) + 1
        size = np.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
        similarity.append(sum(v * b.get(k, 0) for k, v in a.items()) / size if size else 0.0)
        near, here = {w for ws in stems[max(0, g - 3):g] for w in ws}, set(stems[g])
        overlap.append(len(near & here) / max(1, len(here)))
    s = {"overlap": -np.array(overlap), "narrator": [not TURN.match(t) and t[0] not in "\"“„«" for t in texts[1:]], "vocabulary": -np.array(similarity), "length": np.log1p([len(w) for w in words[1:]]),
         "time": [bool(TIME.match(t)) for t in texts[1:]], "deixis": [bool(w) and w[0] not in BACKWARD for w in words[1:]]}
    return {k: np.asarray(v, float) for k, v in s.items()}, before


def choose(score, before, count: int, gap: float) -> list[int]:
    """The best `count` paragraphs that stand at least `gap` words apart; without a count all above the cutoff."""
    out: list[int] = []
    level = score.mean() + CUTOFF * score.std()
    for i in np.argsort(-score, kind="stable"):
        if (count and len(out) == count) or (not count and score[i] < level):
            break
        if all(abs(before[i + 1] - before[j]) >= gap for j in out):
            out.append(int(i) + 1)
    return sorted(out)


def propose(text: str, count=0, weights=None, shortest=200) -> dict:
    weights = weights or WEIGHTS
    known = headings(text)
    places = [(s, e) for s, e in paragraphs(text) if not any(a == s and b == e for a, b in known)]
    if len(places) < 4:
        return {"borders": [], "paragraphs": len(places), "note": "The text has fewer than four paragraphs, and borders are sought only between paragraphs"}
    raw, before = signals([text[s:e] for s, e in places])
    z = {k: _z(v) for k, v in raw.items()}
    score = sum(weights[k] * z[k] for k in weights)
    gap = min(shortest, before[-1] / (count + 1) / 3) if count else min(shortest, before[-1] / 12)
    out = []
    for i in choose(score, before, count, gap):
        part = {k: float(weights[k] * z[k][i - 1]) for k in weights}
        out.append({"start": places[i][0], "words_before": int(before[i]), "score": float(score[i - 1]), "reasons": [REASONS[k] for k in sorted(part, key=lambda k: -part[k]) if part[k] > 0.15], "signals": part})
    return {"borders": out, "paragraphs": len(places), "note": ""}


def agreement(proposed: list[int], reference: list[int], before, tolerance: int) -> dict:
    """Both lists hold paragraph numbers. window_diff: share of sliding windows with another number of borders (0 is the same division)."""
    free, hits = set(reference), 0
    for p in proposed:
        near = [g for g in free if abs(before[g] - before[p]) <= tolerance]
        if near:
            free.remove(min(near, key=lambda g: abs(before[g] - before[p])))
            hits += 1
    n = int(before[-1])
    k = max(2, n // (len(reference) + 1) // 2)
    lines = []
    for x in (proposed, reference):
        a = np.zeros(n + 1)
        a[[int(before[i]) for i in x]] = 1
        c = np.cumsum(a)
        lines.append(c[k:] - c[:-k])
    return {"found": hits / len(reference) if reference else None, "right": hits / len(proposed) if proposed else None, "window_diff": float(np.mean(lines[0] != lines[1])) if n > k else None}
