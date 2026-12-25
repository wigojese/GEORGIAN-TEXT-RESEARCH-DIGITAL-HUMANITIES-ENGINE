"""Readings of a word form taken from a treebank: first forms that occur there, then a guess from the ending.

It does not look at the sentence, so it cannot choose between two readings of one form. All readings are kept.
"""
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass

LONGEST_ENDING = 6


@dataclass(frozen=True)
class Reading:
    lemma: str | None
    upos: str | None
    feats: dict
    score: float                       # share among the occurrences this reading rests on; not a probability of being right
    basis: str                         # attested or guessed
    form: str | None = None


@dataclass(frozen=True)
class WrittenReading:
    parts: tuple[Reading, ...]
    score: float


def _script(form: str, lemma: str) -> tuple[int, int, str, str]:
    """How to get from the form to the lemma: cut a letters in front, b at the end, add these strings. Built on their longest common piece."""
    best = (0, 0, 0)
    for i in range(len(form)):
        for j in range(len(lemma)):
            k = 0
            while i + k < len(form) and j + k < len(lemma) and form[i + k] == lemma[j + k]:
                k += 1
            if k > best[0]:
                best = (k, i, j)
    k, i, j = best
    return i, len(form) - i - k, lemma[:j], lemma[j + k:]


def _follow(form: str, s) -> str | None:
    a, b, front, back = s
    return front + form[a:len(form) - b] + back if a + b < len(form) else None


class Attested:
    def __init__(self, name):
        self.name = name
        self.forms: dict[str, Counter] = defaultdict(Counter)
        self.multi: dict[str, Counter] = defaultdict(Counter)
        self.endings: dict[str, Counter] = defaultdict(Counter)
        self.words = self.drafts_left_out = 0

    @classmethod
    def learn(cls, sentences, *, name: str) -> "Attested":
        a = cls(name)
        for s in sentences:
            if s.draft:
                a.drafts_left_out += 1
                continue
            for t in s.tokens:
                if len(t.words) > 1:
                    a.multi[t.form][json.dumps([[w.form, w.lemma, w.upos, w.feats] for w in t.words], ensure_ascii=False, sort_keys=True)] += 1
                for w in t.words:
                    a.words += 1
                    a.forms[w.form][(w.lemma, w.upos, json.dumps(w.feats, ensure_ascii=False, sort_keys=True))] += 1
        for form, readings in a.forms.items():
            if not any(c.isalpha() for c in form):
                continue
            for lemma, upos, _ in readings:
                if lemma:
                    script = _script(form, lemma)
                    for n in range(1, min(LONGEST_ENDING, len(form) - 1) + 1):
                        a.endings[form[-n:]][(script, upos)] += 1      # each form counts once, however often it occurs
        return a

    def fingerprint(self) -> dict:
        body = json.dumps([[f, sorted(map(repr, c.items()))] for f, c in sorted(self.forms.items())], ensure_ascii=False)
        return {"name": self.name, "words": self.words, "forms": len(self.forms), "draft_sentences_left_out": self.drafts_left_out, "sha256": hashlib.sha256(body.encode()).hexdigest()}

    def lookup(self, form: str, *, guess: bool = True, limit: int = 5) -> list[Reading]:
        if form in self.forms:
            c = self.forms[form]
            n = sum(c.values())
            return [Reading(l, u, json.loads(f), k / n, "attested") for (l, u, f), k in sorted(c.items(), key=lambda x: (-x[1], repr(x[0])))[:limit]]
        if not guess:
            return []
        for n in range(min(LONGEST_ENDING, len(form) - 1), 0, -1):
            c = self.endings.get(form[-n:])
            if c:
                total, out = sum(c.values()), []
                for (script, upos), k in sorted(c.items(), key=lambda x: (-x[1], repr(x[0]))):
                    lemma = _follow(form, script)
                    if lemma and all(r.lemma != lemma or r.upos != upos for r in out):
                        out.append(Reading(lemma, upos, {}, k / total, "guessed"))
                    if len(out) == limit:
                        break
                if out:
                    return out
        return []

    def written(self, form: str) -> list[WrittenReading]:
        """Attested divisions of one written word into several syntactic words."""
        c = self.multi.get(form)
        if not c:
            return []
        n = sum(c.values())
        return [WrittenReading(tuple(Reading(l, u, f, k / n, "attested", w) for w, l, u, f in json.loads(p)), k / n) for p, k in sorted(c.items(), key=lambda x: (-x[1], x[0]))]


def evaluate(model: Attested, sentences) -> dict:
    """First reading against the treebank, for words with given borders. Attested, guessed and missing words are counted apart."""
    groups = {b: Counter() for b in ("attested", "guessed")}
    total, missing, any_lemma = 0, 0, 0
    for s in sentences:
        for t in s.tokens:
            for w in t.words:
                total += 1
                r = model.lookup(w.form)
                if not r:
                    missing += 1
                    continue
                g = groups[r[0].basis]
                g["words"] += 1
                g["lemma"] += r[0].lemma == w.lemma
                g["upos"] += r[0].upos == w.upos
                any_lemma += any(x.lemma == w.lemma for x in r)
    share = lambda k: sum(g[k] for g in groups.values()) / total if total else None
    return {"words": total, "lemma": share("lemma"), "upos": share("upos"), "lemma_among_first_five": any_lemma / total if total else None, "no_reading": missing,
            **{b: {"words": g["words"], "lemma": g["lemma"] / g["words"] if g["words"] else None, "upos": g["upos"] / g["words"] if g["words"] else None} for b, g in groups.items()}}
