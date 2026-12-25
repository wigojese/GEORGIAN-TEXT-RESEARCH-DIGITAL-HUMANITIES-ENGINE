"""Exports the data of the four pilot pages from the gtrdh database. The output quotes private texts: never put it in the repository."""
import json, re, sys
from bisect import bisect_right
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import psycopg

OUT = Path(sys.argv[1]); OUT.mkdir(exist_ok=True)
POEM, CAST, STYLE, REUSE = 1, 144, 151, 193
SNIP = 200                                          # the longest quotation the rights record allows
PERIODS = ["ძველი", "კლასიკური", "აღორძინება", "XIX-XX"]
c = psycopg.connect("dbname=gtrdh")
q = lambda s, *a: c.execute(s, a).fetchall()
save = lambda n, d: (OUT / f"{n}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))

title = dict(q("select id,title from document"))
idof = {}
for i, t in sorted(title.items()):
    idof.setdefault(t, i)
# the ids in run parameters are not document ids: the label `work` is the link
meta = {idof[t[1]["work"]]: t[1] for t in q("select parameters->'targets' from analysis_run where id=%s", REUSE)[0][0]}
rep = dict(q("select distinct on (v.document_id) v.document_id,r.id from tokenization k join representation r on r.id=k.representation_id join document_version v on v.id=r.document_version_id order by 1,k.id"))
tokz = dict(q("select representation_id,min(id) from tokenization group by 1"))
body = {d: q("select body from representation where id=%s", rep[d])[0][0] for d in meta}
tokens = {}
dropped = {}
for d in meta:
    t = q("select form,start_pos,end_pos from token where tokenization_id=%s and kind='word' order by ord", tokz[rep[d]])
    seen, bad, words = {}, set(), [x[0] for x in t]
    for i in range(len(words) - 99):                # a stretch of 100 words that stood earlier in the same file is a copy
        h = hash(tuple(words[i:i + 100]))
        if h in seen and i - seen[h] >= 100:
            bad.update(range(i, i + 100))
        else:
            seen.setdefault(h, i)
    tokens[d] = [x for i, x in enumerate(t) if i not in bad]
    if bad:
        dropped[title[d]] = len(bad)
print("copies left out", dropped)
size = {d: len(t) for d, t in tokens.items()}

# ---------- the poem: chapters and stanzas ----------
text = body[POEM]
chapters, stanzas = [], []
for m in re.finditer(r"^(?:# ([IVXLC]+)|(\d+))[ \t]*$", text, re.M):
    if m[1]:
        chapters.append((m.start(), m[1]))
    else:
        stanzas.append((m.start(), int(m[2]), m.end() + 1))
starts = [s[0] for s in stanzas]
def stanza_of(p):
    return bisect_right(starts, p) - 1
def chapter_of(p):
    return bisect_right([x[0] for x in chapters], p) - 1
def stanza_text(i):
    end = min([starts[i + 1] if i + 1 < len(starts) else len(text)] + [x[0] for x in chapters if x[0] > starts[i]][:1])
    return text[stanzas[i][2]:end].strip()
print(len(chapters), len(stanzas))

# ---------- 1. characters ----------
rows = q("select e.preferred_label,m.start_pos,m.end_pos from mention m join entity e on e.id=m.entity_id where m.run_id=%s and e.kind='character' order by 2", CAST)
if not rows:
    rows = q("select e.preferred_label,m.start_pos,m.end_pos from mention m join entity e on e.id=m.entity_id where m.representation_id=%s and e.kind='character' order by 2", rep[POEM])
used = {r[1] for r in q("select payload from run_result where run_id=158 and kind='characters'")[0][0]["rows"]}
print("cast", len(used), "kinds", q("select kind,count(*) from entity group by 1"))
rows = sorted({r for r in rows if r[0] in used}, key=lambda r: r[1])
count = Counter(r[0] for r in rows)
names = [n for n, _ in count.most_common()]
ix = {n: i for i, n in enumerate(names)}
bych = [[0] * len(chapters) for _ in names]
inst = defaultdict(lambda: defaultdict(list))
for n, a, b in rows:
    bych[ix[n]][chapter_of(a)] += 1
    i = stanza_of(a)
    inst[i][ix[n]].append((a - stanzas[i][2], b - stanzas[i][2]))
shared = []
for i, who in sorted(inst.items()):
    if len(who) > 1:
        shared.append({"s": stanzas[i][1], "c": chapter_of(starts[i]), "w": sorted(who), "t": stanza_text(i), "m": [[k, *p] for k in sorted(who) for p in who[k]]})
pairs = Counter((a, b) for x in shared for a in x["w"] for b in x["w"] if a < b)
print(len(rows), "mentions", len(shared), "stanzas", [(names[a], names[b], n) for (a, b), n in pairs.most_common(6)], len(pairs))
expected = {tuple(sorted((ix[r[1][0]], ix[r[1][1]]))): [r[2], round(r[3], 1), round(r[5], 4)] for r in q("select payload from run_result where run_id=158 and kind='pairs'")[0][0]["rows"] if r[0] == "paragraphs" and set(r[1]) <= set(ix)}
save("network", {"names": names, "count": [count[n] for n in names], "by": bych, "in": [sorted(stanzas[i][1] for i, w in inst.items() if k in w) for k in range(len(names))],
                 "chapters": [[lab, min((s[1] for s in stanzas if chapter_of(s[0]) == k), default=0), max((s[1] for s in stanzas if chapter_of(s[0]) == k), default=0)] for k, (_, lab) in enumerate(chapters)],
                 "shared": shared, "expected": [[a, b, *v] for (a, b), v in expected.items()], "stanzas": len(stanzas), "all": [[stanzas[i][1], chapter_of(starts[i]), stanza_text(i), [[k, *p] for k in sorted(w) for p in w[k]]] for i, w in sorted(inst.items())]})

# ---------- 2. style ----------
kin = [idof[t[1]["work"]] for t in q("select parameters->'targets' from analysis_run where id=%s", STYLE)[0][0]]
F = {d: Counter(x[0] for x in tokens[d]) for d in meta}
tot = Counter()
for d in kin:
    for w, n in F[d].items():
        tot[w] += n / size[d]
top = [w for w, _ in sorted(tot.items(), key=lambda x: (-x[1], x[0]))[:1000]]
save("style", {"texts": [[title[d], meta[d].get("period"), meta[d].get("genre"), size[d]] for d in kin], "words": top, "n": [[F[d][w] for w in top] for d in kin]})

# ---------- 3. vocabulary ----------
ROLES = json.loads(Path(__file__).with_name("roles.json").read_text())
def matcher(p):
    return (lambda w: w.startswith(p[:-1])) if p.endswith("-") else (lambda w: w == p)
docs = sorted(meta, key=lambda d: (PERIODS.index(meta[d]["period"]), -size[d]))
def around(d, a, b, half=62):
    t = body[d]
    l, r = max(0, a - half), min(len(t), b + half)
    while l > 0 and not t[l - 1].isspace(): l += 1
    while r < len(t) and not t[r].isspace(): r -= 1
    sq = lambda s: re.sub(r"\s+", " ", re.sub(r"^[#\d\s]+$", " ", s, flags=re.M))
    return [sq(t[l:a]).lstrip(), t[a:b], sq(t[b:r]).rstrip()]
out = []
for role in ROLES:
    ws = []
    for p in role["words"]:
        f = matcher(p); n = []; ex = []
        for k, d in enumerate(docs):
            hit = [x for x in tokens[d] if f(x[0])]
            n.append(len(hit))
            if hit:
                x = hit[len(hit) // 2]
                ex.append([k, around(d, x[1], x[2])])
        ws.append({"w": p, "n": n, "ex": ex})
    out.append({"role": role["role"], "words": ws})
save("words", {"periods": PERIODS, "texts": [[title[d], PERIODS.index(meta[d]["period"]), meta[d].get("genre"), size[d]] for d in docs], "roles": out, "dropped": dropped})
psz = Counter()
for d in docs: psz[meta[d]["period"]] += size[d]
print(dict(psz))
for r in out:
    for w in r["words"]:
        print(r["role"], w["w"], [round(1e4 * sum(n for n, d in zip(w["n"], docs) if meta[d]["period"] == p) / psz[p], 1) for p in PERIODS])

# ---------- 4. shared passages ----------
def words_in(d, a, b):
    return [x for x in alltok(d) if x[1] >= a and x[2] <= b]
_all = {}
def alltok(d):
    if d not in _all:
        _all[d] = q("select form,start_pos,end_pos from token where tokenization_id=%s and kind='word' order by ord", tokz[rep[d]])
    return _all[d]
def marked(d, a, b, keep):
    """The passage cut to SNIP letters, as pieces [text, shared 0/1]."""
    t, out, p = body[d], [], a
    b = min(b, a + SNIP)
    for i, (f, s, e) in enumerate(words_in(d, a, b)):
        if s > p: out.append([re.sub(r"\s*\n[#\s\dIVXLC]*\n\s*|\s*\n\s*", "\n", t[p:s]), 0])   # without the numbers of stanzas and chapters
        out.append([t[s:e], int(i in keep)]); p = e
    return out
pr = []
for r in q("select payload from run_result where run_id=%s and kind='passages'", REUSE)[0][0]["rows"]:
    d0, a, b, d1, a1, b1, cls, sw, sc, same, texts, _ = r
    if d0 != POEM: d0, a, b, d1, a1, b1 = d1, a1, b1, d0, a, b
    A, B = [x[0] for x in words_in(d0, a, b)], [x[0] for x in words_in(d1, a1, b1)]
    ka, kb = set(), set()
    for i, w in enumerate(A):
        for j, v in enumerate(B):
            if w == v or (min(len(w), len(v)) > 3 and SequenceMatcher(None, w, v).ratio() >= .75): ka.add(i); kb.add(j)
    iw = words_in(d0, a, b); hits = defaultdict(list)           # shared words by stanza, places counted from the stanza's first letter
    for i in ka: hits[stanza_of(iw[i][1])].append([iw[i][1] - stanzas[stanza_of(iw[i][1])][2], iw[i][2] - stanzas[stanza_of(iw[i][1])][2]])
    pr.append({"h": [[stanzas[i][1], v] for i, v in hits.items()], "s": stanzas[stanza_of(a)][1], "c": chapter_of(a), "d": d1, "k": cls, "n": sw, "score": round(sc, 1), "p": marked(d0, a, b, ka), "o": marked(d1, a1, b1, kb), "at": round(a1 / len(body[d1]), 3), "a": a, "a1": a1, "b1": b1})
ds = sorted({x["d"] for x in pr}, key=lambda d: (PERIODS.index(meta[d]["period"]), -sum(x["d"] == d for x in pr)))
# one stanza word by word beside its repetitions
A0 = 189147; si = stanza_of(A0); st = stanza_text(si); s0 = stanzas[si][2]
base = [x for x in alltok(POEM) if s0 <= x[1] and x[2] <= s0 + len(st)]
line = [text[s0:x[1]].count("\n") for x in base]
al = []
for x in pr:
    if stanza_of(x["a"]) != si: continue
    t = alltok(x["d"]); lo = next(i for i, y in enumerate(t) if y[1] >= x["a1"]); hi = max(i for i, y in enumerate(t) if y[2] <= x["b1"]) + 1
    cand = [y[0] for y in t[max(0, lo - 6):hi + 6]]; pos = t[max(0, lo - 6):hi + 6]; W = [y[0] for y in base]
    # best alignment by similarity of spelling
    S = lambda u, v: 2 if u == v else (1 if SequenceMatcher(None, u, v).ratio() >= .6 else -2)
    n, m = len(W), len(cand); H = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            H[i][j] = max(H[i-1][j-1] + S(W[i-1], cand[j-1]), H[i-1][j], H[i][j-1])
    i, j, cell = n, m, [None] * n
    while i and j:
        if H[i][j] == H[i-1][j-1] + S(W[i-1], cand[j-1]) and S(W[i-1], cand[j-1]) > 0:
            cell[i-1] = body[x["d"]][pos[j-1][1]:pos[j-1][2]] if W[i-1] == cand[j-1] or x["a1"] <= pos[j-1][1] < x["b1"] or SequenceMatcher(None, W[i-1], cand[j-1]).ratio() >= .75 else None; i -= 1; j -= 1
        elif H[i][j] == H[i-1][j]: i -= 1
        else: j -= 1
    if cell[3] and not cell[2]: cell[2] = ""
    al.append({"d": ds.index(x["d"]), "k": x["k"], "cell": cell})
    print(title[x["d"]], x["k"], cell)
for x in pr:
    x["d"] = ds.index(x["d"]); [x.pop(k) for k in ("a", "a1", "b1")]
pr.sort(key=lambda x: (x["s"], x["d"]))
save("reuse", {"texts": [[title[d], PERIODS.index(meta[d]["period"]), meta[d].get("genre"), size[d]] for d in ds], "periods": PERIODS, "chapters": [[lab, min(s[1] for s in stanzas if chapter_of(s[0]) == k)] for k, (_, lab) in enumerate(chapters)], "stanzas": len(stanzas), "links": pr, "st": {s: stanza_text(next(i for i, x in enumerate(stanzas) if x[1] == s)) for s in sorted({h[0] for x in pr for h in x["h"]})},
               "stanza": {"s": stanzas[si][1], "words": [text[x[1]:x[2]] for x in base], "line": line, "rows": al}})
print(len(pr), Counter(x["k"] for x in pr), "stanza", stanzas[si][1], st)
