"""Normalization profiles: named, versioned lists of rules, one per period and purpose. There is no universal profile."""
import re
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import yaml

Edits = Iterator[tuple[int, int, str]]
LETTER = "\u10d0-\u10ff"


@dataclass(frozen=True)
class Rule:
    id: str
    edits: Callable[[str], Edits]
    note: str
    find: str | None = None            # for rules written by a researcher
    replace: str | None = None


@dataclass(frozen=True)
class Profile:
    name: str
    version: str
    purpose: str
    stages: tuple[str, ...]            # periods it was made for
    layer: str                         # normalized: spelling kept. analytical: spelling differences removed, for searching and counting only
    rules: tuple[Rule, ...]

    @property
    def variant(self) -> str:
        return f"{self.name}@{self.version}"

    def as_dict(self) -> dict:
        return {"purpose": self.purpose, "stages": list(self.stages), "layer": self.layer,
                "rules": [{"id": r.id, "note": r.note, **({"find": r.find, "replace": r.replace} if r.find else {})} for r in self.rules]}


def _regex(id, pattern, replacement, note) -> Rule:
    p = re.compile(pattern)

    def edits(text):
        for m in p.finditer(text):
            new = replacement(m) if callable(replacement) else replacement
            if new != m[0]:
                yield m.start(), m.end(), new
    return Rule(id, edits, note)


def _nfc(text) -> Edits:
    """Compose letter by letter, so that every change has a place."""
    if unicodedata.is_normalized("NFC", text):
        return
    starts = [i for i, c in enumerate(text) if not unicodedata.combining(c)]
    if not starts or starts[0] != 0:
        starts.insert(0, 0)
    pieces = [(s, e, unicodedata.normalize("NFC", text[s:e])) for s, e in zip(starts, starts[1:] + [len(text)])]
    if "".join(p[2] for p in pieces) != unicodedata.normalize("NFC", text):      # e.g. conjoining Hangul: letters join across pieces
        yield 0, len(text), unicodedata.normalize("NFC", text)
        return
    yield from ((s, e, new) for s, e, new in pieces if new != text[s:e])


def _to_mkhedruli(m) -> str:
    out = []
    for c in m[0]:
        o = ord(c)
        out.append(chr(o + 0x30 if o < 0x10D0 else o - 0x1C90 + 0x10D0 if 0x1C90 <= o <= 0x1CBF else o - 0x2D00 + 0x10D0))
    return "".join(out)


RULES = {r.id: r for r in (
    Rule("nfc", _nfc, "Unicode form NFC"),
    _regex("line-hyphen", "[\u00ac\u00ad][ \t]*\r?\n[ \t]*", "", "a word divided at a line end with ¬ or a soft hyphen is joined; an ordinary hyphen is left alone"),
    _regex("invisible", "[\u00ad\u200b-\u200d\u2060\ufeff]", "", "soft hyphens and zero-width characters removed"),
    _regex("whitespace", "[^\\S\n]*(?:\r?\n[^\\S\n]*)+|[^\\S\n]+", lambda m: "\n\n" if m[0].count("\n") > 1 else "\n" if "\n" in m[0] else " ",
           "runs of spaces become one space; single line breaks stay; several become one blank line"),
    _regex("mkhedruli", "[\u10a0-\u10c5\u10c7\u10cd\u2d00-\u2d25\u2d27\u2d2d\u1c90-\u1cba\u1cbd-\u1cbf]", _to_mkhedruli,
           "Asomtavruli, Nuskhuri and Mtavruli written with the same letters in Mkhedruli"),
    _regex("quotes", "[„“”«»‟]", '"', "all double quotation marks alike"),
    _regex("dashes", "[‐‑–―]", lambda m: "-" if m[0] in "‐‑" else "—", "hyphens alike, dashes alike"),
    _regex("ellipsis", r"\.{3,}", "…", "three or more full stops become one sign"),
    _regex("digraph-u", "ოჳ", "უ", "the digraph ოჳ read as უ"),
    _regex("we", "ჳ", "ვი", "ჳ read as ვი: სიტყჳსა, სიტყვისა"),
    _regex("u-before-vowel", "უ(?=[აეიოუ])", "ვ", "უ before a vowel read as ვ: ჩუენ, ჩვენ. Also hits real უ, as in გაუადვილა"),
    _regex("he", "ჱჲ?|ეჲ", "ე", "ჱ and ეჲ read as ე"),
    _regex("hie", "ჲ", "ი", "ჲ read as ი"),
    _regex("har", "ჴ", "ხ", "ჴ read as ხ"),
    _regex("hoe", "ჵ", "ო", "ჵ read as ო"),
)}
CLEAN = ("nfc", "line-hyphen", "invisible", "whitespace")


def _profile(name, purpose, stages, layer, *ids) -> Profile:
    return Profile(name, "1", purpose, stages, layer, tuple(RULES[i] for i in ids))


BUILT_IN = {p.name: p for p in (
    _profile("clean", "remove what a reader cannot see; spelling, script and punctuation stay", ("old", "middle", "new", "modern"), "normalized", *CLEAN),
    _profile("historical-letters", "one script for reading and for tools that know only Mkhedruli; old letters and spelling stay", ("old", "middle"), "normalized", *CLEAN, "mkhedruli"),
    _profile("modern", "one script and one set of punctuation marks; spelling stays", ("new", "modern"), "normalized", *CLEAN, "mkhedruli", "quotes", "dashes", "ellipsis"),
    _profile("old-search", "find a word in all its old spellings. Never evidence for the history of spelling or sounds", ("old", "middle", "new"), "analytical",
             *CLEAN, "mkhedruli", "quotes", "dashes", "ellipsis", "digraph-u", "we", "u-before-vowel", "he", "hie", "har", "hoe"),
)}


def from_dict(d: dict) -> Profile:
    """A researcher's own profile: built-in rule names and literal replacements. No patterns, so that anyone can read what it does."""
    missing = {"name", "version", "purpose", "stages", "layer", "rules"} - set(d)
    if missing:
        raise ValueError(f"The profile lacks: {', '.join(sorted(missing))}")
    if d["name"] in BUILT_IN:
        raise ValueError(f"'{d['name']}' is the name of a built-in profile. Choose another")
    if d["layer"] not in ("normalized", "analytical"):
        raise ValueError("The layer of a profile is 'normalized' (spelling kept) or 'analytical' (spelling differences removed)")
    rules = []
    for r in d["rules"]:
        if isinstance(r, str):
            if r not in RULES:
                raise ValueError(f"There is no rule '{r}'. Known: {', '.join(RULES)}")
            rules.append(RULES[r])
        else:
            find, new, rid = str(r.get("find") or ""), str(r.get("replace") or ""), str(r.get("id") or "")
            if not find or not rid or rid in RULES or rid == "copy":
                raise ValueError("Your own rule needs a new 'id', a 'find' text that is not empty, and 'replace'")
            base = _regex(rid, re.escape(find), lambda m, new=new: new, r.get("note", ""))
            rules.append(Rule(rid, base.edits, base.note, find, new))
    return Profile(str(d["name"]), str(d["version"]), str(d["purpose"]), tuple(d["stages"]), d["layer"], tuple(rules))


def load(name_or_path: str) -> Profile:
    if name_or_path in BUILT_IN:
        return BUILT_IN[name_or_path]
    path = Path(name_or_path)
    if not path.is_file():
        raise ValueError(f"There is no profile '{name_or_path}'. Built in: {', '.join(BUILT_IN)}. Or give a YAML file")
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError("A profile file is a YAML mapping")
    return from_dict(d)
