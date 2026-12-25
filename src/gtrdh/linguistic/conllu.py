"""CoNLL-U, the format of the Universal Dependencies treebanks."""
from dataclasses import dataclass, field


@dataclass
class Word:
    """A syntactic word. A written word may hold several."""
    form: str
    lemma: str | None
    upos: str | None
    xpos: str | None
    feats: dict[str, str]
    head: int | None
    deprel: str | None
    number: int


@dataclass
class Written:
    form: str
    words: list[Word]
    space_after: bool = True


@dataclass
class Sentence:
    tokens: list[Written]
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def draft(self) -> bool:
        return "draft" in self.meta.get("annotation_status", "")


@dataclass
class Placed:
    start: int
    end: int
    tokens: list[tuple[Written, int, int]]
    sentence: Sentence


def _none(v):
    return None if v == "_" else v


def _word(c, form) -> Word:
    feats = dict(x.split("=", 1) for x in c[5].split("|")) if c[5] != "_" else {}
    return Word(form, _none(c[2]) if c[1] != "_" else c[2], _none(c[3]), _none(c[4]), feats, int(c[6]) if c[6].isdigit() else None, _none(c[7]), int(c[0]))


def parse(data: str, *, join_split_words: bool = False) -> list[Sentence]:
    """join_split_words: some treebanks cut endings (სახლ + ში) into separate tokens. Joined again, they are one written word with two parts."""
    out, sent, inside, last_line = [], Sentence([]), (0, 0), 0

    def close():
        nonlocal sent, inside
        if sent.tokens:
            if join_split_words:
                sent.tokens = _join(sent.tokens)
            out.append(sent)
        sent, inside = Sentence([]), (0, 0)

    for n, line in enumerate(data.splitlines(), 1):
        if not line.strip():
            close()
        elif line.startswith("#"):
            k, _, v = line[1:].partition("=")
            sent.meta[k.strip()] = v.strip()
        else:
            c = line.split("\t")
            if len(c) != 10:
                raise ValueError(f"line {n}: a CoNLL-U line has 10 columns, this one has {len(c)}")
            if c[5] != "_" and any("=" not in x for x in c[5].split("|")):
                raise ValueError(f"line {n}: the sixth column holds features such as Case=Nom, not '{c[5]}'")
            space = "SpaceAfter=No" not in c[9].split("|")
            if "." in c[0]:
                continue                               # empty nodes of enhanced graphs stand for nothing written
            if "-" in c[0]:
                a, b = map(int, c[0].split("-"))
                inside = (a, b)
                sent.tokens.append(Written(c[1], [], space))
            elif inside[0] <= int(c[0]) <= inside[1]:
                sent.tokens[-1].words.append(_word(c, c[1]))
            else:
                sent.tokens.append(Written(c[1], [_word(c, c[1])], space))
    close()
    return out


def _join(tokens):
    out = []
    for t in tokens:
        letters = any(ch.isalpha() for ch in t.form)
        if out and letters and not out[-1].space_after and any(ch.isalnum() for ch in out[-1].form):
            p = out[-1]
            out[-1] = Written(p.form + t.form, p.words + t.words, t.space_after)
        else:
            out.append(t)
    return out


def as_text(sentences: list[Sentence]) -> tuple[str, list[Placed]]:
    """The running text. Sentences are divided by a space, or by a line break where the file says a paragraph or document begins."""
    parts, pos, placed = [], 0, []
    for i, s in enumerate(sentences):
        if i:
            gap = "\n\n" if any(k.startswith(("newpar", "newdoc")) for k in s.meta) else " "
            parts.append(gap)
            pos += len(gap)
        text = s.meta.get("text")
        if text is None:
            text = "".join(t.form + (" " if t.space_after else "") for t in s.tokens).rstrip()
        at, row = 0, []
        for t in s.tokens:
            while at < len(text) and text[at].isspace():
                at += 1
            if not text.startswith(t.form, at):
                raise ValueError(f"sentence {s.meta.get('sent_id', i + 1)}: the word '{t.form}' does not stand in the '# text' line at position {at}")
            row.append((t, pos + at, pos + at + len(t.form)))
            at += len(t.form)
        if text[at:].strip():
            raise ValueError(f"sentence {s.meta.get('sent_id', i + 1)}: the '# text' line continues after the last word")
        text = text.rstrip()
        placed.append(Placed(row[0][1], row[-1][2], row, s))
        parts.append(text)
        pos += len(text)
    return "".join(parts), placed


def serialize(sentences: list[list[str]]) -> str:
    """Words without analysis, to be sent to an analyser that must not move word borders."""
    return "".join("".join(f"{i}\t{w}" + "\t_" * 8 + "\n" for i, w in enumerate(s, 1)) + "\n" for s in sentences)
