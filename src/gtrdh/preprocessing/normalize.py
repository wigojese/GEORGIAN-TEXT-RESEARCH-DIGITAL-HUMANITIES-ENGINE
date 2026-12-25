"""Apply a profile and keep, for every changed place, where it was in the source and which rule changed it."""
import re
import unicodedata
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field

from ..ingestion.model import Alignment
from ..problems import Problem
from .profiles import Profile


@dataclass
class Normalized:
    text: str
    alignment: list[Alignment]
    problems: list[Problem] = field(default_factory=list)


def _step(cells, rule_id, edits):
    """One rule over a list of cells [new text, source start, source end, rule].

    A cell with rule None is a plain copy: its text is source[start:end], so it can be split without copying it.
    """
    out, i, offset = [], 0, 0                         # offset: position of cells[i] in the current text
    cells = [list(c) for c in cells]

    def length(c):
        return c[2] - c[1] if c[3] is None else len(c[0])

    for start, end, new in edits:
        while i < len(cells) and offset + length(cells[i]) <= start:
            out.append(cells[i])
            offset += length(cells[i])
            i += 1
        c = cells[i]
        prefix = ""
        if c[3] is None:
            if offset < start:
                out.append([None, c[1], c[1] + start - offset, None])
                c[1] += start - offset
                offset = start
        else:
            prefix = c[0][:start - offset]            # the edit begins inside a place that another rule already changed
        names, source_start, suffix = [], c[1], ""
        while True:
            c = cells[i]
            if c[3] and c[3] not in names:
                names.append(c[3])
            stop = offset + length(c)
            if stop > end and c[3] is None:
                c[1] += end - offset
                source_end, offset = c[1], end
                break
            if stop > end:
                suffix = c[0][end - offset:]
            source_end, offset = c[2], stop
            i += 1
            if stop >= end:
                break
        out.append([prefix + new + suffix, source_start, source_end, "+".join(dict.fromkeys("+".join([*names, rule_id]).split("+")))])
    return out + cells[i:]


def apply(text: str, profile: Profile) -> Normalized:
    cells = [[None, 0, len(text), None]] if text else []

    def joined():
        return "".join(text[s:e] if r is None else t for t, s, e, r in cells)
    for rule in profile.rules:
        if edits := list(rule.edits(joined())):
            cells = _step(cells, rule.id, edits)
    align, pos = [], 0
    for t, s, e, r in cells:
        n = e - s if r is None else len(t)
        if s == e and not n:
            continue
        if r is None and align and align[-1].rule == "copy":
            align[-1].end, align[-1].parent_end = pos + n, e
        else:
            align.append(Alignment(pos, pos + n, s, e, r or "copy"))
        pos += n
    out = joined()
    problems = []
    hyphens = list(re.finditer(r"(?<=[^\W\d_])-\n(?=[^\W\d_])", out))
    if hyphens:
        problems.append(Problem("line-end-hyphen", "A hyphen at a line end may divide a word or belong to it. It was left as it is", start=hyphens[0].start(), end=hyphens[0].start() + 1, count=len(hyphens)))
    return Normalized(out, align, problems)


class PositionMap:
    """Positions between a derived text and its parent. A changed place always counts as a whole."""

    def __init__(self, alignment):
        self.rows = list(alignment)
        self.starts, self.parent_starts = [r.start for r in self.rows], [r.parent_start for r in self.rows]

    def to_parent(self, start: int, end: int) -> tuple[int, int]:
        """The passage of the parent that [start, end) of the derived text comes from."""
        i = bisect_right(self.starts, start) - 1       # the last row that begins here or earlier: empty rows (deletions) before it are left out
        j = bisect_left(self.starts, end) - 1
        while j > i and self.rows[j].start == self.rows[j].end:
            j -= 1
        if i < 0:
            return 0, 0
        a, b = self.rows[i], self.rows[max(i, j)]
        first = a.parent_start + min(start, a.end) - a.start if a.rule == "copy" else a.parent_start
        if end <= start:
            return first, first
        return first, b.parent_start + min(end, b.end) - b.start if b.rule == "copy" else b.parent_end

    def from_parent(self, start: int, end: int) -> tuple[int, int]:
        """Where a passage of the parent stands in the derived text."""
        i = bisect_right(self.parent_starts, start) - 1
        if i < 0:
            return 0, 0
        a = self.rows[i]
        first = a.start + min(start - a.parent_start, a.end - a.start) if a.rule == "copy" else a.start
        if end <= start:
            return first, first
        b = self.rows[bisect_left(self.parent_starts, end) - 1]
        last = b.start + min(end - b.parent_start, b.end - b.start) if b.rule == "copy" else b.end
        return first, max(first, last)


def changes(source: str, result: Normalized, examples: int = 3) -> list[dict]:
    """What each rule did, with the first few places: the comparison of the original with the normalized text."""
    out: dict[str, dict] = {}
    for r in result.alignment:
        if r.rule != "copy":
            d = out.setdefault(r.rule, {"rule": r.rule, "count": 0, "examples": []})
            d["count"] += 1
            if len(d["examples"]) < examples:
                d["examples"].append({"at": r.parent_start, "from": source[r.parent_start:r.parent_end], "to": result.text[r.start:r.end]})
    return sorted(out.values(), key=lambda d: (-d["count"], d["rule"]))


def unicode_forms(text: str) -> dict:
    nfc, nfd = unicodedata.normalize("NFC", text), unicodedata.normalize("NFD", text)
    return {"characters": len(text), "is_nfc": nfc == text, "is_nfd": nfd == text, "nfc_characters": len(nfc), "nfd_characters": len(nfd),
            "combining_marks": sum(1 for c in text if unicodedata.combining(c))}
