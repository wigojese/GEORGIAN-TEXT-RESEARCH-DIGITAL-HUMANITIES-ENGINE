"""Checks on Unicode text. Nothing here changes the text."""
import re
import unicodedata
from collections import Counter

from .legacy import legacy_score
from .problems import Problem

SUSPICION_THRESHOLD = 0.5


def script_of(ch: str) -> str | None:
    o = ord(ch)
    if 0x10A0 <= o <= 0x10CD:
        return "asomtavruli"
    if 0x2D00 <= o <= 0x2D2D:
        return "nuskhuri"
    if 0x10D0 <= o <= 0x10FF and o != 0x10FB:
        return "mkhedruli"
    if 0x1C90 <= o <= 0x1CBF:
        return "mtavruli"
    if not ch.isalpha():
        return None
    name = unicodedata.name(ch, "UNKNOWN").split()[0].lower()
    return name if name in ("latin", "greek", "cyrillic", "armenian", "hebrew", "arabic", "syriac", "coptic") else "other"


GEORGIAN = {"asomtavruli", "nuskhuri", "mkhedruli", "mtavruli"}


def script_profile(text: str) -> Counter:
    """How many letters of each script. The four Georgian scripts are counted apart."""
    per_char = Counter(text)
    out: Counter = Counter()
    for ch, n in per_char.items():
        if s := script_of(ch):
            out[s] += n
    return out


def _located(text, pattern, code, message):
    hits = list(re.finditer(pattern, text))
    if hits:
        yield Problem(code, message, start=hits[0].start(), end=hits[0].end(), count=len(hits))


def check(text: str) -> list[Problem]:
    """Problems with the position of the first case and the number of cases."""
    out = [
        *_located(text, "\ufffd", "replacement-character", "Characters were lost before this file reached us (U+FFFD)"),
        *_located(text, "[\ue000-\uf8ff]", "private-use-character", "Characters whose meaning depends on a font (private use area)"),
        *_located(text, r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]", "control-character", "Control characters inside the text"),
        *_located(text, "\u00ad", "soft-hyphen", "Soft hyphens inside words"),
    ]
    mixed = []
    for m in re.finditer(r"[^\W\d_]+", text):
        scripts = {s for c in m[0] if (s := script_of(c))}
        if scripts & GEORGIAN and scripts - GEORGIAN - {"other"}:
            mixed.append(m)
    if mixed:
        out.append(Problem("mixed-script-word", "A word mixes Georgian letters with letters of another script",
                           start=mixed[0].start(), end=mixed[0].end(), count=len(mixed)))
    if not unicodedata.is_normalized("NFC", text):
        out.append(Problem("not-nfc", "The text is not in Unicode form NFC. It was left as it is", "info"))
    if len(text) >= 100 and (score := legacy_score(text)) > SUSPICION_THRESHOLD:
        out.append(Problem("legacy-georgian-suspected",
                           f"This looks like Georgian typed in an old font encoding (score {score:.2f}). Confirm to have it decoded"))
    return out
