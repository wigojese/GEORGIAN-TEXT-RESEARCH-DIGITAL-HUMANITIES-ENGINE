"""What every reader returns, and the helper that builds text together with its marks."""
from dataclasses import dataclass, field
from typing import Any

from ..legacy import decode, status_of_font
from ..problems import Problem


class ImportRefused(Exception):
    """The file cannot be imported as it is. The message says why and what would help."""


@dataclass
class Mark:
    """A part of the text: page, paragraph, verse line, gap. Zero length is allowed."""
    kind: str
    start: int
    end: int
    label: str | None = None
    value: dict[str, Any] | None = None


@dataclass
class Alignment:
    start: int
    end: int
    parent_start: int
    parent_end: int
    rule: str


@dataclass
class Layer:
    layer: str                          # diplomatic or corrected
    variant: str
    text: str
    marks: list[Mark] = field(default_factory=list)
    derived_from: str | None = None     # variant of the parent layer
    alignment: list[Alignment] = field(default_factory=list)


@dataclass
class Extraction:
    kind: str                           # reader that was used
    media_type: str
    layers: list[Layer]
    problems: list[Problem] = field(default_factory=list)
    hints: dict[str, str] = field(default_factory=dict)   # metadata found in the file: suggestions, never accepted by themselves
    parameters: dict[str, Any] = field(default_factory=dict)

    @property
    def main(self) -> Layer:
        """The diplomatic layer that people read."""
        return next(l for l in reversed(self.layers) if l.layer == "diplomatic")


class TextBuilder:
    """Collects text and marks. Remembers which characters were typed in a legacy font."""

    def __init__(self):
        self.parts: list[str] = []
        self.fonts: list[tuple[int, int, str | None]] = []
        self.pos = 0
        self.marks: list[Mark] = []

    def add(self, text: str, font: str | None = None):
        if text:
            self.parts.append(text)
            if self.fonts and self.fonts[-1][2] == font:
                self.fonts[-1] = (self.fonts[-1][0], self.pos + len(text), font)
            else:
                self.fonts.append((self.pos, self.pos + len(text), font))
            self.pos += len(text)

    def ends_with(self, chars: str) -> bool:
        return bool(self.parts) and self.parts[-1][-1] in chars

    def new_line(self):
        """Start a new line unless we are at the start of the text or of a line."""
        if self.parts and not self.ends_with("\n"):
            self.add("\n")

    def mark(self, kind, start, end=None, label=None, value=None):
        self.marks.append(Mark(kind, start, self.pos if end is None else end, label, value))

    @property
    def text(self) -> str:
        return "".join(self.parts)

    def layers(self, problems: list[Problem]) -> list[Layer]:
        """One layer normally. Two when a verified legacy font occurs: the codes as they stand in the file, and the letters they draw."""
        raw = self.text
        marks = [m for m in self.marks if m.end <= len(raw)]
        spans = [(s, e, f, status_of_font(f)) for s, e, f in self.fonts]
        for name in sorted({f for s, e, f, st in spans if st == "suspected" and any(c.isalpha() and c.isascii() for c in raw[s:e])}):
            first = next(s for s, e, f, _ in spans if f == name)
            problems.append(Problem("legacy-font-unverified", f"Font {name} may hide Georgian behind Latin codes. Its table is not verified, so the text was not decoded", start=first, end=first + 1))
        if not any(st == "verified" for *_, st in spans):
            return [Layer("diplomatic", "default", raw, marks)]
        out, align, unmapped = [], [], []
        for s, e, f, st in spans:
            piece, rule = raw[s:e], "copy"
            if st == "verified":
                d = decode(piece)
                unmapped += [s + i for i in d.unmapped]
                piece, rule = d.text, "legacy:" + f.split(";")[0].strip()
            out.append(piece)
            if align and align[-1].rule == rule:
                align[-1].end = align[-1].parent_end = e
            else:
                align.append(Alignment(s, e, s, e, rule))
        if unmapped:
            problems.append(Problem("legacy-unmapped-character", "Letters in a legacy font that the table does not contain were left as they are",
                                    start=min(unmapped), end=min(unmapped) + 1, count=len(unmapped)))
        problems.append(Problem("legacy-decoded", "Text in a legacy Georgian font was decoded. The codes of the file are kept as a separate layer", "info"))
        return [Layer("diplomatic", "as_encoded", raw), Layer("diplomatic", "default", "".join(out), marks, "as_encoded", align)]
