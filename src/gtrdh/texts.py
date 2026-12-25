"""A stored text as the analyses see it, and what an analysis is."""
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from .runs import Method


@dataclass
class Word:
    form: str
    start: int
    end: int
    sentence: int
    lemma: str | None = None
    reading: tuple | None = None       # (part of speech, features, basis)
    options: int = 0                   # readings on offer; more than one means doubt


@dataclass
class Text:
    document: int
    representation: int
    tokenization: int
    title: str
    stage: str
    layer: str
    labels: dict
    role: str | None
    words: list[Word]
    sentences: int
    marks: Counter
    parts: list[int]                   # starts of the divisions named in the text
    show_full: bool
    snippet: int
    draft: bool = False
    unread: int = 0
    annotation: int | None = None
    body: str = ""
    mentions: list = field(default_factory=list)            # of the chosen register, see characters/cast.py
    wordlist: list = field(default_factory=list)            # entries of the chosen list of themes, see themes/lists.py
    sets: dict = field(default_factory=dict)                # marks made by people: id -> set, see narrative/units.py

    def series(self, unit="form") -> list[str]:
        return [w.form for w in self.words] if unit == "form" else [w.lemma for w in self.words if w.lemma]

    def by_sentence(self, unit="form") -> list[list[str]]:
        out: dict[int, list] = {}
        for w in self.words:
            if (v := w.form if unit == "form" else w.lemma):
                out.setdefault(w.sentence, []).append(v)
        return list(out.values())


@dataclass
class Output:
    tables: dict[str, list[dict]] = field(default_factory=dict)
    facts: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    run_id: int | None = None
    same: bool | None = None


@dataclass(frozen=True)
class Analysis:
    method: Method
    run: Callable
    defaults: dict
    facts_origin: str = "B_measurement"
    needs: tuple = ()                  # body, one (text), cast (a register of characters), list (of themes), lemmas


def method(code, name, maturity, question, variables, assumptions, confounders, limits, version="1") -> Method:
    return Method(code, version, name, maturity, question, variables, assumptions, confounders, limits)
