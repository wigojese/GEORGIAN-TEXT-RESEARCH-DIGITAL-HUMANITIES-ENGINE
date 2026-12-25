"""Names in a script without capital letters.

Case endings show which words belong to one name; who bears the name is for a person to decide.
A title or a kinship word ("the king", "the mother") is a name only if the register says so. Pronouns and omitted subjects are not resolved.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from ..narrative.speech import VERB

TAIL = r"(?:ცაღა|ვეც|ცა|აც|ც|ვე|ღა|მე|ო|ა)?"
# An ending, the case it shows. Postpositions stand after the dative or the genitive.
AFTER_CONSONANT = [("erg", "მანც?|მა"), ("gen", "ისი?|ისა|ის(?:თვის|თჳს|გან|კენ|თანა|ებრ|ებური|ანი?)|ისა(?:თვის|თჳს|გან|დმი)|ითგან"), ("dat", "ს|სა"), ("post", "თან|ზე|ზედ|ში|შიგან|სავით|სთან|სა(?:თანა|ზედა)|ივით"), ("adv", "ად|ადა|ამდე|ამდის"),
                   ("ins", "ით|ითა|ითურთ|იდან"), ("plural", "ნი|თა|თ|ებ[ა-ჵ]*|ნო")]
AFTER_VOWEL = [("erg", "მ|მა|მან"), ("gen", "სი|ჲსი?|ჲსა|ს(?:თვის|თჳს|გან|კენ)|ჲს(?:თჳს|გან|ა)|სა(?:თვის|თჳს|გან)"), ("dat/gen", "ს|სა"), ("post", "სთან|ზე|ზედ|ში|სავით"), ("nom", "ჲ"), ("adv", "დ|მდე|მდის"), ("ins", "თი|თ|თა|თურთ|დან"), ("voc", "ვ|ვო"),
               ("plural", "ნი|თა|ებ[ა-ჵ]*|ნო")]
SHORTENED = [("gen", "ის|ისა|ისი|ის(?:თვის|თჳს|გან|კენ)"), ("ins", "ით|ითა")]
KIN = frozenset("მამა დედა შვილი ვაჟი ქალი ასული ძე ძმა და დაი ძმაჲ დაჲ მამაჲ დედაჲ ცოლი ქმარი მეუღლე ბებია პაპა ბიძა დეიდა მამიდა სიძე რძალი დედამთილი მამამთილი სიდედრი სიმამრი დედინაცვალი მამინაცვალი გერი".split())
TITLES = frozenset("მეფე დედოფალი ხელმწიფე თავადი ბატონი ქალბატონი მღვდელი ხუცესი ეპისკოპოსი კათალიკოზი პიტიახში ერისთავი ვეზირი სულთანი შაჰი ხანი ბეგი ფაშა მოურავი მამასახლისი მსახური მოძღვარი მასწავლებელი ექიმი დიაკვანი".split())
SURNAME = re.compile(r".{2,}(?:შვილი|ძე|იანი|ანი|ავა|აია|უა|ური|ული|ელი)$")


@lru_cache(maxsize=4096)
def pattern(name: str, fixed=False):
    """A function: the case of a written word if it is a form of the name, else None. fixed: a final ი belongs to the stem (გიორგი, გიორგიმ)."""
    exact, rules = {}, []
    if not fixed and name.endswith("ი") and len(name) > 2 and name[-2] not in "აეიოუ":
        base = name[:-1]
        exact = {name: "nom", base: "bare", base + "ო": "voc", base + "ც": "nom"}
        rules, stems = [*AFTER_CONSONANT, ("erg", "იმ|იმა|იმან"), ("post", "ისთან|იზე|იში")], [base]
    elif name[-1] in "აეიოუ":
        exact, rules, stems = {name: "nom"}, AFTER_VOWEL, [name]
    else:
        exact, rules, stems = {name: "bare", name + "ი": "nom", name + "ო": "voc"}, AFTER_CONSONANT, [name]
    out = [(c, re.compile(re.escape(s) + f"(?:{e})" + TAIL)) for s in stems for c, e in rules]
    if name[-1] in "აე" and len(name) > 3:
        out += [(c, re.compile(re.escape(name[:-1]) + f"(?:{e})" + TAIL)) for c, e in SHORTENED]
    tail = re.compile(re.escape(name) + r"(?:ცა|ც|ვე|ღა)")
    voc = re.compile(re.escape(name) + "ო")

    def case(form: str) -> str | None:
        if form in exact:
            return exact[form]
        if tail.fullmatch(form):
            return "nom"
        if voc.fullmatch(form):
            return "voc"
        return next((c for c, p in out if p.fullmatch(form)), None)
    return case


@dataclass(frozen=True)
class Mention:
    first: int
    last: int
    names: tuple[str, ...]             # more than one: the form may mean either
    case: str
    form: str = ""                     # the form in the register that matched


def mentions(words: list[str], register: dict[str, list[str]]) -> list[Mention]:
    """register: name of the person -> forms that mean this person. The longest form wins; a form shared by two people stays open."""
    by_start: dict[str, list] = {}
    for person, forms in register.items():
        for f in dict.fromkeys(forms):
            parts = f.split()
            if parts:
                by_start.setdefault(parts[0][:2], []).append((parts, person, f))
    seen = set(words)
    fixed = {f: f.endswith("ი") and not seen.isdisjoint((f + "მ", f + "მა", f + "მან")) for forms in register.values() for x in forms for f in x.split()}
    out, i = [], 0
    while i < len(words):
        best: dict[int, list] = {}
        for parts, person, f in by_start.get(words[i][:2], ()):
            n = len(parts)
            if i + n <= len(words):
                cases = [pattern(p, fixed[p])(w) for p, w in zip(parts, words[i:i + n])]
                if all(cases) and "plural" not in cases[-1:]:
                    best.setdefault(n, []).append((person, cases[-1], f, sum(w == p for p, w in zip(parts, words[i:i + n]))))
        if not best:
            i += 1
            continue
        n = max(best)
        people = tuple(sorted({p for p, *_ in best[n]}))
        form = max(best[n], key=lambda x: x[3])
        out.append(Mention(i, i + n - 1, people, form[1], form[2]))
        i += n
    return out


def _bases(form: str) -> list[str]:
    """Dictionary forms this word would have if it stood in the ergative, the case of the acting person in the aorist."""
    out = []
    if re.search(r"[იო]დამ?ა?$", form):                # სახლიდამ: from the house
        return out
    if m := re.fullmatch(r"(.{2,}[^აეიოუჲ])(?:მან|მა)(?:ც|ცა|ვე|ო)?", form):
        out.append(m[1] + "ი")
    if m := re.fullmatch(r"(.+[აეიოუ])(?:მან|მა|მ)(?:ც|აც|ცა|ვე|ო)?", form):
        out.append(m[1])
    return out


def candidates(words: list[str], known: dict[str, int] | None, least=2, limit=80) -> list[dict]:
    """Words that act (ergative) and are rare in other texts. A list to choose from, not a list of characters."""
    counts, n = Counter(words), len(words)
    total = sum(known.values()) if known else 0
    acting, near_verb = Counter(), Counter()
    for i, w in enumerate(words):
        for b in _bases(w):
            acting[b] += 1
            near_verb[b] += any(VERB.fullmatch(x) for x in words[max(0, i - 3):i + 4])
    if total:                                          # in Old Georgian a name acts without an ending: ჰრქუა ვარსქენ
        for i, w in enumerate(words):
            if len(w) > 3 and w[-1] not in "აეიოუჲ" and w[-1].isalpha() and not VERB.fullmatch(w):
                acting[w] += 0
                near_verb[w] += any(VERB.fullmatch(x) for x in words[max(0, i - 3):i + 4])
    groups: dict[str, list] = {}
    for w in counts:
        groups.setdefault(w[:2], []).append(w)
    rows = []
    for b, a in acting.items():
        p = pattern(b)
        forms = {w: p(w) for w in groups.get(b[:2], ()) if p(w)}
        forms = {w: c for w, c in forms.items() if c != "plural"}
        k = sum(counts[w] for w in forms)
        if k < least or (len(forms) < 2 and a < 2) or (not a and len(set(forms.values())) < 2):
            continue
        ratio = math.log2((k + 0.5) / n / ((sum(known.get(w, 0) for w in forms) + 0.5) / total)) if total else None
        kind = "kinship word" if b in KIN else "title" if b in TITLES else "surname ending" if SURNAME.fullmatch(b) and " " not in b and len(b) > 6 else ""
        rows.append({"name": b, "count": k, "acting": a, "near_speech_verb": near_verb[b], "forms": dict(sorted(((w, counts[w]) for w in forms), key=lambda x: -x[1])[:8]), "cases": len(set(forms.values())), "log_ratio": ratio, "hint": kind})
    if total:
        rows = [r for r in rows if r["log_ratio"] >= 5 or r["hint"]]
    rows.sort(key=lambda r: (-(r["log_ratio"] >= 5) if total else 0, -r["count"] if total else -r["near_speech_verb"], -r["count"], r["name"]))
    taken, out = set(), []
    for r in rows:                                     # ანზორა and ანზორი share forms: the first covers the second
        fresh = [w for w in r["forms"] if w not in taken]
        r["shares_forms"] = len(fresh) < len(r["forms"])
        taken.update(r["forms"])
        if fresh:
            out.append(r)
    return out[:limit]
