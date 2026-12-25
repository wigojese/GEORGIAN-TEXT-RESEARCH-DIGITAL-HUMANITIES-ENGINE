"""Who appears together. Being in one paragraph is not friendship, and many mentions are not power.

Units are sets of names. Chance is measured by sliding one person's appearances along the text, which keeps their clustering.
"""
from collections import Counter
from itertools import combinations

import networkx as nx
import numpy as np


def _counts(units):
    return Counter(tuple(sorted(p)) for u in units for p in combinations(sorted(u), 2))


def pairs(units: list[set]) -> list[dict]:
    n, alone, out = len(units), Counter(x for u in units for x in u), []
    where = {k: np.array([k in u for u in units], float) for k in alone}
    for (a, b), c in _counts(units).items():
        slid = np.rint(np.fft.irfft(np.fft.rfft(where[a]) * np.conj(np.fft.rfft(where[b])), n)) if n > 1 else np.array([c])
        out.append({"pair": [a, b], "together": c, "expected": alone[a] * alone[b] / n, "jaccard": c / (alone[a] + alone[b] - c), "p": float((slid >= c).mean())})
    return sorted(out, key=lambda r: (-r["together"], r["pair"]))


def graph(units) -> nx.Graph:
    g = nx.Graph()
    g.add_nodes_from(sorted({x for u in units for x in u}))
    g.add_edges_from((a, b, {"weight": c}) for (a, b), c in sorted(_counts(units).items()))
    return g


def _strength(units, names):
    s = Counter()
    for u in units:
        for x in u:
            s[x] += len(u) - 1
    return np.array([s[x] for x in names])


def measures(units: list[set], resamples=200, seed=0) -> dict:
    g = graph(units)
    names, between = list(g), nx.betweenness_centrality(g)
    strength = _strength(units, names)
    rng, ranks = np.random.default_rng(seed), []
    for _ in range(resamples):
        s = _strength([units[i] for i in rng.integers(0, len(units), len(units))], names)
        ranks.append([1 + int((s > v).sum()) for v in s])
    ranks = np.array(ranks).reshape(resamples, len(names))
    rows = [{"character": x, "degree": g.degree(x), "strength": int(strength[i]), "betweenness": between[x], "rank": 1 + int((strength > strength[i]).sum()),
             "rank_low": float(np.percentile(ranks[:, i], 2.5)), "rank_high": float(np.percentile(ranks[:, i], 97.5)), "first_in_resamples": float((ranks[:, i] == 1).mean())} for i, x in enumerate(names)]
    return {"characters": sorted(rows, key=lambda r: (r["rank"], r["character"])), "density": nx.density(g), "parts": nx.number_connected_components(g) if names else 0}


def groups(units: list[set], seed=0, random_networks=200) -> dict:
    """Groups of the network, beside the modularity reached when everybody's places are slid along the text at random."""
    g = graph(units)
    if g.number_of_edges() < 3:
        return {"groups": [], "modularity": None, "random_mean": None, "random_at_least": None}

    def split(net):
        found = nx.community.greedy_modularity_communities(net, weight="weight")
        return found, nx.community.modularity(net, found, weight="weight")
    found, q = split(g)
    rng, chance, n = np.random.default_rng(seed), [], len(units)
    where = {x: [i for i, u in enumerate(units) if x in u] for x in g}
    for _ in range(random_networks):
        slid: list[set] = [set() for _ in units]
        for x, places in where.items():
            by = int(rng.integers(n))
            for i in places:
                slid[(i + by) % n].add(x)
        h = graph(slid)
        chance.append(split(h)[1] if h.number_of_edges() else 0.0)
    return {"groups": [sorted(c) for c in found], "modularity": q, "random_mean": float(np.mean(chance)), "random_at_least": float(np.mean(np.array(chance) >= q - 1e-12))}
