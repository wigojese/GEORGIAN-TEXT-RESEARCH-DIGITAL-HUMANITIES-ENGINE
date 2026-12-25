"""Georgian typed with old fonts, where Latin key codes were drawn as Georgian letters.

The table is that of AcadNusx. It was checked on Word files that name this font: see docs/methodology/legacy-encoding.md.
Decoding is one character to one character, so positions in the encoded and the decoded text are the same.
"""
import re
from typing import NamedTuple

LETTERS = dict(zip("abgdevzTiklmnopJrstufqRySCcZwWxjh", "აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ", strict=True))
# Seen in the checked files: Á where the text needs ჲ (უსხეულოჲთა), and ` ~ as quotation marks.
EXTRA = {"Á": "ჲ", "`": "„", "~": "“"}
TABLE = LETTERS | EXTRA

VERIFIED_FONTS = {"acadnusx"}
# Names of the same family of fonts. Their tables were not checked, so their text is reported and not decoded by itself.
SUSPECTED = re.compile(r"(?i)^(acad|lit ?nusx|lit ?mtavr|geo ?dumba|geo[_ ]|grigolia|spliteracad|chveulebrivi|dumbadze)")


class Decoded(NamedTuple):
    text: str
    unmapped: set[int]


def status_of_font(name: str | None) -> str | None:
    """'verified', 'suspected' or None. Word processors may write 'Font;Fallback'."""
    first = (name or "").split(";")[0].strip()
    if first.lower() in VERIFIED_FONTS:
        return "verified"
    return "suspected" if SUSPECTED.match(first) else None


def decode(encoded: str) -> Decoded:
    out, unmapped = [], set()
    for i, ch in enumerate(encoded):
        out.append(TABLE.get(ch, ch))
        if ch not in TABLE and ch.isalpha() and ord(ch) < 0x250:
            unmapped.add(i)
    return Decoded("".join(out), unmapped)


FUNCTION_WORDS = {"da", "ar", "aris", "rom", "romelic", "es", "is", "magram", "misi", "Tu", "rogorc", "mxolod", "Semdeg", "Cven", "xolo", "ara"}


def legacy_score(text: str) -> float:
    """0 to 1: how much the Latin-letter words of a text behave like encoded Georgian. A suspicion, not a proof."""
    words = re.findall(r"[A-Za-z]{2,}", text)
    if len(words) < 8:
        return 0.0
    n = len(words)
    function = sum(w in FUNCTION_WORDS for w in words) / n
    inner_capitals = sum(bool(re.search(r"[a-z][TJRSCZW]|^[TJRSCZW][a-z]*[TJRSCZW]", w)) for w in words) / n
    vowel_end = sum(w[-1] in "aeiou" or w.endswith("s") for w in words) / n
    return min(1.0, 3 * function) * 0.4 + min(1.0, 6 * inner_capitals) * 0.4 + max(0.0, (vowel_end - 0.5) * 2) * 0.2
