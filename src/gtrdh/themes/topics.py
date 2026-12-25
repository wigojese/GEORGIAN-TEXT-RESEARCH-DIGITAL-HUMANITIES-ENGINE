"""Topic models with the checks that tell whether a topic means anything.

A topic is a list of words that tend to stand in the same stretches of text. It is not a theme: naming it is an interpretation.
"""
from collections import Counter

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix

from .reuse import folder

MODELS = ("nmf", "lda")
ONE_AUTHOR, TOP = 0.6, 10


def _chunks(texts, size):
    """Stretches of equal length. A rest shorter than half of that is added to the last one."""
    out = []
    for t, words in enumerate(texts):
        n = max(1, round(len(words) / size)) if words else 0
        out += [(t, k, len(words) * k // n, len(words) * (k + 1) // n) for k in range(n)]
    return out


def _table(texts, size, stem, frequent, min_texts, labels=None):
    fold = folder()
    chunks = _chunks(texts, size)
    keys = [[fold(w)[:stem] if stem else fold(w) for w in t] for t in texts]
    total, spread, forms = Counter(k for t in keys for k in t), Counter(k for _, k in {(labels[i] if labels and labels[i] else i, k) for i, t in enumerate(keys) for k in t}), {}
    for t, ks in zip(texts, keys):
        for w, k in zip(t, ks):
            forms.setdefault(k, Counter())[w] += 1
    glue = {k for k, _ in sorted(total.items(), key=lambda x: (-x[1], x[0]))[:frequent]}
    within = Counter(k for t, _, a, b in chunks for k in set(keys[t][a:b]))
    vocabulary = sorted(k for k in total if k not in glue and spread[k] >= min_texts and within[k] >= 3 and len(k) > 2)
    at = {k: i for i, k in enumerate(vocabulary)}
    rows, cols, vals = [], [], []
    for r, (t, _, a, b) in enumerate(chunks):
        for k, n in Counter(x for x in keys[t][a:b] if x in at).items():
            rows.append(r), cols.append(at[k]), vals.append(n)
    x = csr_matrix((np.array(vals, float), (rows, cols)), shape=(len(chunks), len(vocabulary)))
    return chunks, x, [min(forms[k].items(), key=lambda f: (-f[1], f[0]))[0] for k in vocabulary]


def _weighted(x):
    df = np.asarray((x > 0).sum(0)).ravel()
    w = x.copy()
    w.data = 1 + np.log(w.data)
    w = w.multiply(np.log((1 + x.shape[0]) / (1 + df)) + 1).tocsr()
    length = np.sqrt(np.asarray(w.multiply(w).sum(1)).ravel())
    return csr_matrix(w.multiply(1 / np.where(length > 0, length, 1)[:, None]))


def _model(x, model, k, seed):
    from sklearn.decomposition import NMF, LatentDirichletAllocation
    if model == "nmf":
        m = NMF(k, init="nndsvda", max_iter=400, random_state=seed)
        share = m.fit_transform(_weighted(x))
    else:
        m = LatentDirichletAllocation(k, learning_method="batch", max_iter=25, doc_topic_prior=0.1, topic_word_prior=0.01, random_state=seed)
        share = m.fit_transform(x)
    s = share.sum(1, keepdims=True)
    return share / np.where(s > 0, s, 1), m.components_ / np.maximum(m.components_.sum(1, keepdims=True), 1e-12)


def _coherence(words, has):
    """Mean normalized pointwise mutual information of the pairs, from stretches that hold both words."""
    n, v = has.shape[0], []
    for i, a in enumerate(words):
        for b in words[i + 1:]:
            both, pa, pb = (has[:, a] & has[:, b]).mean(), has[:, a].mean(), has[:, b].mean()
            v.append(-1.0 if both == 0 else 1.0 if both == 1 else float(np.log(both / (pa * pb)) / -np.log(both)))
    return float(np.mean(v)) if n and v else 0.0


def fit(texts, labels, *, model="nmf", topics=12, chunk=500, stem=5, frequent=150, min_texts=3, resamples=5, seed=0) -> dict:
    """min_texts: a word must occur with so many authors, or texts where no author is given. This keeps the names of one story out."""
    chunks, x, words = _table(texts, chunk, stem, frequent, min_texts, labels)
    if len(chunks) < 3 * topics or len(words) < 2 * TOP:
        raise ValueError(f"{len(chunks)} stretches with {len(words)} usable words are too few for {topics} topics. Take fewer topics, shorter stretches or more texts")
    share, weight = _model(x, model, topics, seed)
    has, tops = np.asarray(x.todense() > 0), [np.argsort(-w, kind="stable")[:TOP] for w in weight]
    rng = np.random.default_rng(seed)
    # Chance: words as frequent as those of the topics, drawn at random.
    order = np.argsort(-has.sum(0), kind="stable")
    rank = np.empty(len(order), int)
    rank[order] = np.arange(len(order))
    drawn = [[order[min(len(order) - 1, max(0, rank[w] + int(rng.integers(-15, 16))))] for w in t] for t in tops for _ in range(5)]
    chance = float(np.mean([_coherence(list(dict.fromkeys(d)), has) for d in drawn]))
    # Stability: the model again on four fifths of the stretches, topics matched by their words.
    overlap = np.zeros((resamples, topics))
    for r in range(resamples):
        rows = np.sort(rng.choice(len(chunks), round(0.8 * len(chunks)), replace=False))
        other = [set(np.argsort(-w, kind="stable")[:TOP].tolist()) for w in _model(x[rows], model, topics, seed + r + 1)[1]]
        table = np.array([[len(set(t.tolist()) & o) / TOP for o in other] for t in tops])
        a, b = linear_sum_assignment(-table)
        overlap[r, a] = table[a, b]
    owner, named = np.array([labels[t] or "?" for t, *_ in chunks]), sorted({l or "?" for l in labels})
    out = []
    for k in range(topics):
        amount = share[:, k].sum() or 1.0
        by_author = {a: float(share[owner == a, k].sum() / amount) for a in named}
        big = max(by_author, key=lambda a: (by_author[a], a))
        by_text = [float(np.mean([share[r, k] for r, c in enumerate(chunks) if c[0] == t])) if any(c[0] == t for c in chunks) else 0.0 for t in range(len(texts))]
        out.append({"topic": k + 1, "words": [{"word": words[w], "weight": float(weight[k, w])} for w in tops[k]], "share": float(share[:, k].mean()), "coherence": _coherence(tops[k].tolist(), has),
                    "stability": float(overlap[:, k].mean()) if resamples else None, "largest_author": big, "largest_author_share": by_author[big],
                    "one_author": big if by_author[big] >= ONE_AUTHOR and by_author[big] > 1.5 * float((owner == big).mean()) else None, "by_text": by_text,
                    "stretches": [{"text": chunks[r][0], "first": chunks[r][2], "last": chunks[r][3], "share": float(share[r, k])} for r in np.argsort(-share[:, k], kind="stable")[:5]]})
    return {"topics": sorted(out, key=lambda t: -t["share"]), "chance_coherence": chance, "stretches": len(chunks), "usable_words": len(words)}


def likeness(texts, *, chunk=300, stem=5, frequent=150, top=50, seed=0) -> dict:
    """Stretches of different texts with the most alike vocabulary. Not the same as alike in meaning."""
    chunks, x, words = _table(texts, chunk, stem, frequent, 1)
    if len(chunks) < 2 or not words:
        raise ValueError("The texts are too short")
    w = _weighted(x)
    s = np.asarray((w @ w.T).todense())
    text = np.array([c[0] for c in chunks])
    other = text[:, None] < text[None, :]
    pairs = np.argwhere(other)
    v = s[other]
    order = np.argsort(-v, kind="stable")[:top]
    mean = np.zeros((len(texts), len(texts)))
    for a in range(len(texts)):
        for b in range(len(texts)):
            block = s[np.ix_(text == a, text == b)]
            mean[a, b] = block.mean() if a != b and block.size else 0
    named = lambda i, j: [words[k] for k in np.argsort(-(w[int(i)].multiply(w[int(j)])).toarray()[0], kind="stable")[:6] if w[int(i), k] * w[int(j), k] > 0]
    return {"pairs": [{"a": chunks[i][0], "a_chunk": chunks[i][1], "a_words": chunks[i][2:], "b": chunks[j][0], "b_chunk": chunks[j][1], "b_words": chunks[j][2:], "likeness": float(s[i, j]), "shared_words": named(i, j)} for i, j in pairs[order]],
            "texts": mean.tolist(), "usual": float(np.median(v)) if len(v) else 0.0, "top_hundredth": float(np.quantile(v, 0.99)) if len(v) else 0.0, "stretches": len(chunks)}
