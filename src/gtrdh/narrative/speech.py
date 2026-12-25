"""Direct speech by its written signs: quotation marks, a dash at the start of a paragraph, and the particle -ო.

A rule finds signs, not speech as such. Speech without a sign, free indirect speech and thoughts are not found.
"""
import re
from dataclasses import dataclass

VERB = re.compile(r"(?<![ა-ჵ])[ა-ჵ-]*(?:"
                  r"რქ[უჳვ]|თქ[ვუ](?!ენ)|(?<!მო)თხა?რ|ტყოდ|ტყ[ჳვ]ი|ტყუის|მიუგ|კითხ|ბრძან|ა[ხჴ]სენ|კადრ|პასუხ|უბნებ|ევედრ|ღაღად|უბნობ|თვალა|"
                  r"ამბობ|ამბო(?![ა-ჵ])|დაუმატ|განაგრძ|ძახ|ყვირ|კივლ|სთხოვ|ლაპარაკ|ჩურჩულ|ფიქრ|ცინა|ცინოდ|ხარხარ|ღიმ|ოხრ|ბუტბუტ|ბურდღუნ|საყვედურ|შეუტი|შენიშნ|თანხმ|აწყვეტინ|ხუმრ|მიმართ[ა-ჲ]|დასძინ|მოსთქ|წამოიწყ|ჩაერ|ჩაილაპარაკ)"
                  r"[ა-ჵ-]*")
OPEN_ONLY, CLOSE_ONLY, EITHER = "„«", "»", "“”\"‟"
PARAGRAPH = re.compile(r"(?:(?!\n[ \t]*\n)[\s\S])+")
REMARK = re.compile(r"(?<=[,.!?…:])\s*[-–—]\s+")
TURN = re.compile(r"\s*[-–—]\s*(?=\S)")
PARTICLE = re.compile(r"([^.:;!?]{0,200}):\s*((?:(?!:\s)[\s\S]){1,800}?[ა-ჵ]-ო)(?![ა-ჵ-])")


@dataclass
class Speech:
    start: int
    end: int
    sign: str                          # quotes, dash or particle
    closed: bool = True
    level: int = 1                     # 2 inside other speech
    clause: tuple[int, int] | None = None      # the narrator's words that introduce it
    verb: str | None = None
    turn: int = 0                      # pieces of one turn share a number


def _trim(text, s, e, chars=" \t\r\n,-–—:."):
    while s < e and text[s] in chars:
        s += 1
    while e > s and text[e - 1] in " \t\r\n,-–—:":
        e -= 1
    return s, e


def _verb(text, s, e):
    m = VERB.search(text, s, e)
    return m[0] if m else None


def _before(text, at, low):
    """The clause that ends at the opening mark."""
    s = max(low, at - 200)
    cut = max((text.rfind(c, s, _trim(text, s, at)[1]) for c in ".!?…;»”“"), default=-1)
    return _trim(text, max(s, cut + 1), at)


def _after(text, at, high):
    m = re.compile(r"[^.!?…;„«:]*").match(text, min(at + 1, high), min(high, at + 200))
    return _trim(text, m.start(), m.end())


def _quotes(text, a, b) -> list[Speech]:
    stack, out, last = [], [], None
    for i in range(a, b):
        c = text[i]
        if text.startswith(",,", i) and i + 2 < b and not text[i + 2].isspace():
            stack.append(i + 1)
            continue
        if c not in OPEN_ONLY + CLOSE_ONLY + EITHER:
            continue
        before, after = text[i - 1] if i > a else " ", text[i + 1] if i + 1 < b else " "
        opens = c in OPEN_ONLY or (c in EITHER and (before == ":" or ((before.isspace() or before in "([-–—") and not after.isspace())))
        if opens:
            stack.append(i)
        elif stack:
            s = stack.pop()
            out.append(Speech(s + 1, i, "quotes", level=len(stack) + 1))
            last = i
    for depth, s in enumerate(stack, 1):               # one closing mark may end two speeches; with none the paragraph ends it
        end = last if last is not None and last > s else b
        out.append(Speech(s + 1, end, "quotes", closed=end != b, level=depth))
    out.sort(key=lambda x: (x.start, -x.end))
    keep = []
    for x in out:
        s, e = _before(text, x.start - 1, a)
        verb = _verb(text, s, e)
        if verb is None:
            s, e = _after(text, x.end, b)
            verb = _verb(text, s, e)
        if verb:
            x.clause, x.verb = (s, e), verb
        words = re.findall(r"[ა-ჵⴀ-ⴥႠ-Ⴥ]+", text[x.start:x.end])
        introduced = verb and (text[x.clause[0]:x.start].rstrip("„“”«\" ").endswith((":", ",")) or x.clause[0] >= x.end)
        if len(words) >= 4 or introduced or (words and re.search(r"[!?…]", text[x.start:x.end])):
            keep.append(x)
    return keep


def _turn(text, a, b) -> list[Speech]:
    """- speech - remark of the narrator - speech"""
    cuts = [a, *(p for m in REMARK.finditer(text, a, b) for p in (m.start(), m.end())), b]
    pieces = [(cuts[i], cuts[i + 1]) for i in range(0, len(cuts), 2)]
    remark = [i % 2 == 1 and bool(_verb(text, s, s + _first_words(text, s, e))) for i, (s, e) in enumerate(pieces)]
    out, found = [], None
    for (s, e), r in zip(pieces, remark):
        if r:
            if found is None:
                found = (s, e)
        elif out and out[-1][2]:                       # the piece before was speech too: the dash belongs to it
            out[-1] = (out[-1][0], e, True)
            continue
        out.append((s, e, not r))
    result = []
    for s, e, speech in out:
        s, e = s + len(text[s:e]) - len(text[s:e].lstrip()), s + len(text[s:e].rstrip())
        if speech and s < e:
            result.append(Speech(s, e, "dash", clause=found, verb=_verb(text, *found) if found else None))
    return result


def _after_colon(text, a, b) -> list[Speech]:
    """Speech that begins with a dash inside a paragraph, after a clause with a verb of speech."""
    for m in re.compile(r":\s*[-–—]\s+").finditer(text, a, b):
        s, e = _before(text, m.start(), a)
        if verb := _verb(text, s, e):
            found = _turn(text, m.end(), b)
            for x in found:
                x.clause, x.verb = (s, e), verb
            return found
    return []


def _first_words(text, s, e, n=7):
    words = list(re.finditer(r"\S+", text[s:e]))
    return words[min(n, len(words)) - 1].end() if words else 0


def find(text: str) -> list[Speech]:
    out, no, before = [], 0, None
    for m in PARAGRAPH.finditer(text):
        a, b = m.start(), m.end()
        if not text[a:b].strip():
            continue
        t = TURN.match(text, a, b)
        found = _turn(text, t.end(), b) if t else _quotes(text, a, b) or _after_colon(text, a, b)
        if t and found and found[0].clause is None and before and text[before[0]:before[1]].rstrip().endswith(":"):
            s, e = _before(text, before[0] + len(text[before[0]:before[1]].rstrip()) - 1, before[0])
            if verb := _verb(text, s, e):
                for x in found:
                    x.clause, x.verb = (s, e), verb
        if t and found:
            no += 1
        for x in found:
            if not t:
                no += 1
            x.turn = no
        out += found
        before = (a, b)
    taken = [(x.start, x.end) for x in out]
    if sum(e - s for s, e in taken) * 20 < len(text):   # a text that marks its speech otherwise is not searched for the particle
        for m in PARTICLE.finditer(text):
            s, e = _trim(text, *m.span(1))
            verb = _verb(text, s, e)
            if verb and not any(p < m.end(2) and m.start(2) < q for p, q in taken):
                no += 1
                out.append(Speech(m.start(2), m.end(2), "particle", clause=(s, e), verb=verb, turn=no))
        out.sort(key=lambda x: x.start)
    return out
