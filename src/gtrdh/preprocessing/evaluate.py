"""Compare our word and sentence borders with a treebank."""
from ..linguistic.conllu import as_text, parse
from .tokenize import sentences, tokenize


def borders(gold, found) -> dict:
    g, f = set(gold), set(found)
    right = len(g & f)
    p, r = (right / len(f) if f else None), (right / len(g) if g else None)
    return {"precision": p, "recall": r, "f1": 2 * right / (len(g) + len(f)) if g or f else None, "gold": len(g), "found": len(f), "right": right}


def evaluate(conllu: str, period: str, *, join_split_words=False, colon_ends=False, examples=15) -> dict:
    """Sentences are joined by one space, so nothing in the text shows where the treebank divides them."""
    s = parse(conllu, join_split_words=join_split_words)
    text, placed = as_text(s)
    gold = [(a, b) for p in placed for _, a, b in p.tokens]
    toks = tokenize(text, period)
    found = [(t.start, t.end) for t in toks]
    letters = lambda spans: [x for x in spans if any(c.isalnum() for c in text[x[0]:x[1]])]
    gs, fs = [(p.start, p.end) for p in placed], sentences(text, toks, period, colon_ends=colon_ends)
    wrong = sorted(set(gold) ^ set(found))
    return {"period": period, "tokens": borders(gold, found), "words": borders(letters(gold), letters(found)), "sentences": borders(gs, fs),
            "token_differences": [{"passage": text[max(0, a - 12):b + 12], "span": text[a:b], "in": "treebank" if (a, b) in set(gold) else "program"} for a, b in wrong[:examples]]}
