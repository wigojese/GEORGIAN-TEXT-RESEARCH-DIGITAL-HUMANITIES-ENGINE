"""Written words and sentences. The rules are visible and named; accuracy by period is in docs/methodology/preprocessing.md."""
import re
import unicodedata
from dataclasses import dataclass

VERSION = "1"
RULES = {"old": "georgian-historical", "middle": "georgian-historical", "new": "georgian-modern", "modern": "georgian-modern"}

# Abbreviations written with a full stop, collected from the training part of the treebank UD_Georgian-GLC and from general use.
ABBREVIATIONS = set("""ა.შ ა.გ ახ ახლანდ აზერ ბერძნ გ გვ გერმ გვიანდ დ დაახლ დაბ დას აღმ ე.ი ე.წ ვ ინგლ ინტ იტალ იხ კ ლათ ლიტ მ.შ მაგ მდ მისთ მლნ მლრდ მილ ათ ნახ პროფ აკად რუს
ს სს სახ სოფ სტ სხვ ტ უ ფრანგ ქ ქართ შდრ ჩ.გ ჩრდ ძვ წ წწ ჩვ.წ ძვ.წ ჰ""".split())
MAY_END_SENTENCE = {"ა.შ.", "სხვ.", "მისთ.", "ა.შ", "წ.", "წწ."}
L = r"[^\W\d_][\u0300-\u036f\u0483-\u0489\ufe20-\ufe2f]*"
# Letters with editorial brackets inside or at the edge of the word: ქ(რისტ)ე, შ[ეიწყალ]ე. A bracket around whole words is not part of them.
GROUP = rf"(?:\((?:{L})+\)|\[(?:{L})+\]|⟨(?:{L})+⟩|<(?:{L})+>|{{(?:{L})+}})"
WORD = rf"(?:(?:{L})+(?:{GROUP}(?:{L})*)*|{GROUP}(?:{L})+(?:{GROUP}(?:{L})*)*)"
LATIN = "A-Za-z\u0370-\u03ff"
# H2O, 5α: digits belong to Latin and Greek letters. After Georgian letters a digit is usually a footnote number and stays apart.
WORD = rf"{WORD}(?:(?<=[{LATIN}])\d+(?:{L})*)*"
NUMBER = r"\d+(?:[.,:]\d+)*(?:[-–/]\d+(?:[.,]\d+)*)?(?:%(?=-))?"
TOKEN = re.compile(rf"(?P<number>{NUMBER}(?:(?:[-‐‑]|(?=[{LATIN}])){WORD}(?:[-‐‑]{WORD})*)?)|(?P<word>{WORD}(?:[-‐‑'’](?:{WORD}|\d+))*)|(?P<space>\s+)|(?P<run>\.{{2,}}|[!?]{{2,}})|(?P<other>.)", re.S)
DOTTED = re.compile(rf"(?:{L})+(?:\.(?:{L})+)*\.?")
ENDS = {".", "!", "?", "…", "჻", "։"}
CLOSERS = set("\"“”»’)]")


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    form: str
    kind: str                          # word, number, punctuation, symbol


def _rules(period):
    if period not in RULES:
        raise ValueError(f"Unknown period '{period}'. Use one of: {', '.join(RULES)}")
    return RULES[period]


def _abbreviation(text, pos):
    """The end of an abbreviation or an initial that starts here, or None."""
    m = DOTTED.match(text, pos)
    if not m or not m[0]:
        return None
    s = m[0]
    if s.endswith(".") and (s[:-1] in ABBREVIATIONS or len(s) == 2):
        return m.end()
    if "." in s.rstrip(".") and s.rstrip(".") in ABBREVIATIONS:
        return m.end()
    head = s.split(".")[0]                             # ი.გოგებაშვილი: an initial without a space
    if "." in s and (len(head) == 1 or head in ABBREVIATIONS):
        return pos + len(head) + 1
    return None


def tokenize(text: str, period: str) -> list[Token]:
    modern = _rules(period) == "georgian-modern"
    out, pos = [], 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        end, kind = m.end(), m.lastgroup
        if kind == "word" and modern and (stop := _abbreviation(text, pos)):
            end = stop
        if kind in ("run", "other"):
            kind = "punctuation" if unicodedata.category(text[pos])[0] == "P" else "symbol"
        if kind != "space":
            out.append(Token(pos, end, text[pos:end], kind))
        pos = end
    return out


def sentences(text: str, tokens: list[Token], period: str, *, breaks=(), colon_ends: bool = False) -> list[tuple[int, int]]:
    """Sentence spans. `breaks` are positions no sentence may cross, such as the starts of paragraphs. A blank line is always one."""
    _rules(period)
    ends = ENDS | ({":"} if colon_ends else set())
    breaks = sorted(set(breaks) | {m.end() for m in re.finditer(r"\n[^\S\n]*\n\s*", text)})
    out, start, last, closed, b = [], None, None, False, 0
    for i, t in enumerate(tokens):
        crossed = False
        while b < len(breaks) and breaks[b] <= t.start:
            crossed, b = crossed or start is not None, b + 1
        if start is not None and (crossed or (closed and not (t.form in CLOSERS and t.start == last) and t.form not in ENDS)):
            out.append((start, last))
            start, closed = None, False
        if start is None:
            start, closed = t.start, False
        last = t.end
        if t.kind == "punctuation" and (t.form in ends or t.form[0] in ".!?" and len(t.form) > 1):
            closed = True
        elif t.form in MAY_END_SENTENCE and t.form.count(".") + (t.form in ("სხვ.", "მისთ.")) > 1:
            closed = not (i + 1 < len(tokens) and tokens[i + 1].form in {",", ";", ":", ")"})
        elif t.form not in CLOSERS:
            closed = False
    if start is not None:
        out.append((start, last))
    return out
