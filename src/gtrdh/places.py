"""Places in a text that a person names by quoting it."""
import re

from .runs import Refused


def _find(body: str, quote: str, nth, after=0):
    words = str(quote).split()
    if not words:
        raise Refused("An empty quotation names no place")
    hits = [m for m in re.finditer(r"\s+".join(map(re.escape, words)), body) if m.start() >= after]
    if not hits:
        raise Refused(f"'{quote}' is not found in the text layer that is used" + (" after the start of the passage" if after else "") + ". Quote it letter by letter, or give start and end")
    if nth is None and len(hits) > 1 and not after:
        raise Refused(f"'{quote}' occurs {len(hits)} times. Quote more words, or add nth: 1, 2, ...")
    if nth is not None and not 1 <= nth <= len(hits):
        raise Refused(f"'{quote}' occurs {len(hits)} times, so nth: {nth} does not exist")
    return hits[(nth or 1) - 1]


def locate(body: str, place: dict) -> tuple[int, int | None]:
    """place: start and end as positions, or from (with nth if it returns) and to as quotations. The end may stay open."""
    first = None
    if place.get("start") is not None:
        s = int(place["start"])
    elif place.get("from"):
        first = _find(body, place["from"], place.get("nth"))
        s = first.start()
    else:
        raise Refused("Name the place: from (a quotation) or start (a position)")
    if place.get("end") is not None:
        e = int(place["end"])
    elif place.get("to"):
        e = _find(body, place["to"], None, after=max(s, 1)).end()
    else:
        e = None
    if not 0 <= s < (len(body) if e is None else min(e, len(body))) or (e or 0) > len(body):
        raise Refused(f"Positions {s} to {e} are not a passage of this text ({len(body)} characters)")
    return s, e
