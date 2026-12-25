"""Syllables, the two kinds of shairi and rhyme, from the letters alone.

A Georgian syllable has one vowel. A line of shairi has 16 syllables and a border after the eighth. In high shairi each half
divides 4 + 4, in low shairi 5 + 3 or 3 + 5. Here a half is called even if a word ends after its fourth syllable and none
after the third or fifth, uneven if it is the other way round. Stress is not written and not guessed.
"""
import random
import re

VOWEL = re.compile("[აეიოუჱჵ]")
WORD = re.compile("[ა-ჿ]+(?:-[ა-ჿ]+)*")          # a compound with a hyphen is one word
ENUMERATED = re.compile(r"\s*\([ა-ჿ]\)\s*")        # "(ა)" before a line is an editor's mark


def syllables(s: str) -> int:
    return len(VOWEL.findall(s))


def borders(line: str) -> list[int]:
    """Number of syllables up to the end of each word."""
    out, n = [], 0
    for w in WORD.findall(line):
        n += syllables(w)
        out.append(n)
    return out


def halves(line: str) -> tuple[int, tuple[str, ...]]:
    """(syllables, how each half divides). Only lines of 16 syllables with a border after the eighth have halves."""
    b = borders(line)
    n = b[-1] if b else 0
    if n != 16 or 8 not in b:
        return n, ()
    out = []
    for start in (0, 8):
        four, other = start + 4 in b, start + 3 in b or start + 5 in b
        out.append("either" if four and other else "even" if four else "uneven" if other else "none")
    return n, tuple(out)


def kind(lines: list[str]) -> str:
    """high, low, mixed (clear halves of both kinds) or other (no clear half)."""
    seen = {h for x in lines for h in halves(x)[1]} & {"even", "uneven"}
    return {frozenset({"even"}): "high", frozenset({"uneven"}): "low", frozenset(): "other"}.get(frozenset(seen), "mixed")


def rhyme(lines: list[str]) -> tuple[str, int]:
    """(letters that end every line, their syllables). Empty if the lines share no syllable."""
    ends = ["".join(re.findall("[ა-ჿ]", x)) for x in lines]
    k = 0
    while k < min(map(len, ends)) and len({e[-k - 1] for e in ends}) == 1:
        k += 1
    shared = ends[0][-k:] if k else ""
    return (shared, syllables(shared)) if syllables(shared) else ("", 0)


def stanzas(body: str) -> list[list[tuple[int, int]]]:
    """Places of the lines of each stanza. A stanza is a block of at least two lines with letters; numbers are left out."""
    out: list[list[tuple[int, int]]] = [[]]
    at = 0
    for raw in body.split("\n"):
        line = raw.rstrip()
        if not line.strip():
            out.append([])
        elif WORD.search(line):
            m = ENUMERATED.match(line)
            a = m.end() if m else len(line) - len(line.lstrip())
            out[-1].append((at + a, at + len(line)))
        at += len(raw) + 1
    return [s for s in out if len(s) > 1]


def agreement(poem: list[list[str]], *, seed: int, trials=200) -> dict:
    """Do the lines of one stanza keep to one kind? Compared with the same lines dealt out to stanzas by lot."""
    sizes = [len(s) for s in poem]
    lines = [{h for h in halves(x)[1]} & {"even", "uneven"} for s in poem for x in s]

    def share(ls):
        k = clear = one = 0
        for n in sizes:
            seen = set().union(*ls[k:k + n])
            k += n
            clear += bool(seen)
            one += len(seen) == 1
        return one / clear if clear else 0.0
    rng, chance = random.Random(seed), []
    for _ in range(trials):
        mixed = lines[:]
        rng.shuffle(mixed)
        chance.append(share(mixed))
    return {"one_kind": share(lines), "by_chance": sum(chance) / trials, "most_by_chance": max(chance)}


def headings(body: str) -> list[tuple[int, int]]:
    """Single lines with letters between the stanzas. A lone line of verse and signs of a web page are left out."""
    out, at = [], 0
    for block in re.split(r"(\n\s*\n)", body):
        lines = [(m.start(), m.end()) for m in re.finditer(r"[^\n]+", block) if WORD.search(m[0])]
        if len(lines) == 1:
            a, b = lines[0]
            s = block[a:b].strip()
            if "ა" <= s[0] <= "ჿ" and syllables(s) != 16:
                a += len(block[a:b]) - len(block[a:b].lstrip())
                out.append((at + a, at + a + len(s)))
        at += len(block)
    return out
