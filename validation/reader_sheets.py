"""Sheets for an independent reader, and the count of the answers.

Usage: GTRDH_DSN=... reader_sheets.py make sheet.xlsx key.json --reuse RUN --documents ID...      (documents with a register of characters)
       reader_sheets.py count key.json out-directory sheet-of-reader-1.xlsx [sheet-of-reader-2.xlsx]

The sheet quotes the texts, so it stays with the person who may read them. The key says which rows are decoys: do not show it to the reader.
"""
import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

MOST = 300                             # letters of one passage: what the rights records of these texts allow
SHEETS = {
    "საერთო ადგილები": (["პირველი ადგილი", "მეორე ადგილი"], ["იგივე ტექსტია", "მყარი გამოთქმაა", "არაფერი საერთო", "არ ვიცი"], "ერთი და იმავე სიტყვებით ნათქვამია ორივე ადგილი? „იგივე ტექსტია“: ციტატა, გადმონაწერი ან გადამუშავება. „მყარი გამოთქმაა“: ჩვეული ფორმულა, რომელიც ბევრგან გვხვდება."),
    "ვინ ლაპარაკობს": (["ადგილი (მეტყველება ⟦ასეთ⟧ ფრჩხილებშია)", "პროგრამის პასუხი"], ["სწორია", "სხვა ლაპარაკობს", "აქედან არ ჩანს"], "მართლა ის ამბობს ფრჩხილებში ჩასმულ სიტყვებს, ვისაც პროგრამა ასახელებს?"),
    "პირდაპირი მეტყველება": (["აბზაცი (მეტყველება ⟦ასეთ⟧ ფრჩხილებშია)"], ["სწორია", "ზედმეტია ჩასმული", "აკლია", "ორივე შეცდომაა"], "ზუსტად პირდაპირი მეტყველებაა ფრჩხილებში? „ზედმეტია“: მთხრობელის სიტყვებიც მოხვდა. „აკლია“: მეტყველების ნაწილი გარეთ დარჩა."),
    "წინადადებები": (["ნაწყვეტი (საზღვარი | ნიშნით)"], ["სწორია", "ზედმეტი საზღვარი", "აკლია საზღვარი", "ორივე შეცდომაა"], "სწორად არის დაყოფილი წინადადებებად? ნაწყვეტის პირველი და ბოლო წინადადება შეიძლება მოჭრილი იყოს: ეს შეცდომად არ ჩათვალოთ."),
}


def make(a):
    import psycopg

    from gtrdh import study
    from gtrdh.characters.analyses import speakers
    from gtrdh.preprocess import find_tokenization
    rng, rows = np.random.default_rng(a.seed), {k: [] for k in SHEETS}
    with psycopg.connect(os.environ["GTRDH_DSN"]) as c:
        body: dict = {}

        def text(doc):
            if doc not in body:
                body[doc] = study.load(c, find_tokenization(c, doc)[0])
                body[doc].body = c.execute("SELECT body FROM representation WHERE id=%s", (body[doc].representation,)).fetchone()[0]
            return body[doc]
        cut = lambda doc, s, e: text(doc).body[s:min(e, s + MOST)].replace("\n", " / ")
        found = study.show_run(c, a.reuse)["results"]["passages"]
        for kind in ("exact_quotation", "near_quotation", "paraphrase", "shared_expression"):
            mine = [p for p in found if p["class"] == kind]
            for p in (mine[i] for i in rng.permutation(len(mine))[:12]):
                rows["საერთო ადგილები"].append(([cut(p["document"], p["start"], p["end"]), cut(p["other_document"], p["other_start"], p["other_end"])], kind))
            for i, j in rng.permutation(len(mine))[:6].reshape(-1, 2):      # decoys: one half of each of two pairs
                p, q = mine[i], mine[j]
                rows["საერთო ადგილები"].append(([cut(p["document"], p["start"], p["end"]), cut(q["other_document"], q["other_start"], q["other_end"])], "decoy"))
        for doc in a.documents:
            t = text(doc)
            study._prepare(c, [t], ("body", "one", "cast"), {"cast": 0})
            named = [x for x in speakers(t) if x["speaker"]]
            for x in (named[i] for i in rng.permutation(len(named))[:15]):
                s = max(0, x["start"] - 110)
                rows["ვინ ლაპარაკობს"].append(([t.body[s:x["start"]].replace("\n", " / ") + "⟦" + t.body[x["start"]:x["start"] + 190].replace("\n", " / "), x["speaker"]], f"document {doc}"))
        from gtrdh.narrative import speech
        new = [r[0] for r in c.execute("SELECT d.id FROM document d JOIN corpus_member m ON true JOIN representation r ON r.id=m.representation_id JOIN document_version v ON v.id=r.document_version_id AND v.document_id=d.id JOIN corpus_version w ON w.id=m.corpus_version_id JOIN corpus k ON k.id=w.corpus_id WHERE k.name=%s AND m.stratum->>'period'='new' AND m.stratum->>'genre'='prose' ORDER BY d.id", (a.corpus,))]
        for doc in rng.permutation(new)[:40].tolist():
            t = text(doc)
            marks, k = speech.find(t.body), 0
            whole = [p for p in _paragraphs(t.body) if 60 < p[1] - p[0] <= MOST and any(p[0] <= x.start < p[1] or p[0] < x.end <= p[1] for x in marks)]
            for s, e in (whole[i] for i in rng.permutation(len(whole))[:1]):
                out = t.body[s:e]
                for x in sorted((x for x in marks if x.start < e and x.end > s and x.level == 1), key=lambda x: -x.start):
                    i, k = max(x.start, s) - s, min(x.end, e) - s
                    out = out[:i] + "⟦" + out[i:k] + "⟧" + out[k:]
                rows["პირდაპირი მეტყველება"].append(([out.replace("\n", " / ")], f"document {doc}"))
            i = int(rng.integers(0, len(t.words) - 60))
            piece, last = "", t.words[i].start
            for w, v in zip(t.words[i:i + 45], t.words[i + 1:i + 46]):
                gap = t.body[w.end:v.start]            # the mark goes to the first space after the end of the sentence, before an opening dash
                k = next((j for j, ch in enumerate(gap) if ch.isspace()), 0)
                piece += t.body[last:w.end] + (gap[:k] + " |" + gap[k:] if v.sentence != w.sentence else gap)
                last = v.start
            rows["წინადადებები"].append(([piece.replace("\n", " / ")[:MOST]], f"document {doc}"))
    book, key = Workbook(), {}
    note = book.active
    note.title = "როგორ შეავსოთ"
    for line in ("ამოწმებს ადამიანი, რომელმაც პროგრამა არ დაწერა. ეს პასუხები პირველი დამოუკიდებელი შეფასება იქნება.", "თითო ფურცელზე აირჩიეთ პასუხი ყვითელ სვეტში. დანარჩენს ნუ შეცვლით.", "თუ ორი ადამიანი შეავსებს, თითოეულმა ცალკე ასლში იმუშაოს და შედეგი ერთმანეთს არ აჩვენოს.",
                 "ზოგ სტრიქონში განზრახ ჩასმულია არასწორი მასალა. ეს ამოწმებს, რამდენად ენდობა შემმოწმებელი პროგრამას.", "შენიშვნის სვეტი ნებაყოფლობითია.", "ფაილში დაცული ტექსტების მოკლე ნაწყვეტებია: საჯაროდ ნუ გამოაქვეყნებთ."):
        note.append([line])
    note.column_dimensions["A"].width = 110
    for name, (heads, answers, question) in SHEETS.items():
        ws = book.create_sheet(name)
        ws.append([question])
        ws.append(["№", *heads, "პასუხი", "შენიშვნა"])
        order = rng.permutation(len(rows[name]))
        key[name] = [rows[name][i][1] for i in order]
        for n, i in enumerate(order, 1):
            ws.append([n, *rows[name][i][0]])
        column = get_column_letter(len(heads) + 2)
        v = DataValidation(type="list", formula1='"' + ",".join(answers) + '"', allow_blank=True)
        ws.add_data_validation(v)
        v.add(f"{column}3:{column}{len(order) + 2}")
        for row in ws.iter_rows(min_row=2, max_row=len(order) + 2):
            for cell in row:
                cell.alignment, cell.font = Alignment(wrap_text=True, vertical="top"), Font(name="Arial", bold=cell.row == 2)
        for cell in ws[column][2:]:
            cell.fill = PatternFill("solid", fgColor="FFF2CC")
        ws["A1"].font = Font(name="Arial", italic=True)
        ws.column_dimensions["A"].width = 6
        for k in range(len(heads)):
            ws.column_dimensions[get_column_letter(k + 2)].width = 62 if heads[k] != "პროგრამის პასუხი" else 18
        ws.column_dimensions[column].width, ws.column_dimensions[get_column_letter(len(heads) + 3)].width = 22, 30
        ws.freeze_panes = "A3"
    book.save(a.sheet)
    Path(a.key).write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print({k: len(v) for k, v in key.items()})


def _paragraphs(text):
    at = 0
    for p in text.split("\n"):
        if p.strip():
            yield at, at + len(p)
        at += len(p) + 1


def answers_of(path):
    book = load_workbook(path, read_only=True)
    return {name: [r[len(heads) + 1] if len(r) > len(heads) + 1 else None for r in book[name].iter_rows(min_row=3, values_only=True)] for name, (heads, *_) in SHEETS.items()}


def kappa(x, y):
    """Cohen's kappa: agreement of two readers above what their habits alone would give."""
    both = [(a, b) for a, b in zip(x, y) if a and b]
    if not both:
        return None, 0
    n, a, b = len(both), Counter(p for p, _ in both), Counter(q for _, q in both)
    seen, chance = sum(p == q for p, q in both) / n, sum(a[k] * b[k] for k in a) / n ** 2
    return (1.0 if chance == 1 else (seen - chance) / (1 - chance)), n


def count(a):
    from known_authors import write

    from gtrdh.analysis.stats import wilson
    key, readers, rows = json.loads(Path(a.key).read_text(encoding="utf-8")), [answers_of(p) for p in a.sheets], []
    for name, kinds in key.items():
        for who, r in enumerate(readers, 1):
            for kind in dict.fromkeys(kinds if name == "საერთო ადგილები" else ["all"]):
                got = Counter(x for x, k in zip(r[name], kinds) if x and kind in (k, "all"))
                n = sum(got.values())
                for answer, k in got.most_common():
                    low, high = wilson(k, n)
                    rows.append({"sheet": name, "reader": who, "kind": kind, "answer": answer, "count": k, "of": n, "share": k / n, "low": low, "high": high})
        if len(readers) == 2:
            v, n = kappa(readers[0][name], readers[1][name])
            rows.append({"sheet": name, "reader": "both", "kind": "all", "answer": "kappa", "count": None, "of": n, "share": v, "low": None, "high": None})
    if not rows:
        sys.exit("No answers yet")
    write(Path(a.out) / "independent-reader.csv", rows)
    for r in rows:
        print(*(round(v, 2) if isinstance(v, float) else v for v in r.values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(required=True)
    m = s.add_parser("make")
    m.add_argument("sheet"), m.add_argument("key"), m.add_argument("--reuse", type=int, required=True), m.add_argument("--documents", type=int, nargs="+", required=True)
    m.add_argument("--corpus", default="all"), m.add_argument("--seed", type=int, default=1), m.set_defaults(do=make)
    c = s.add_parser("count")
    c.add_argument("key"), c.add_argument("out"), c.add_argument("sheets", nargs="+"), c.set_defaults(do=count)
    a = p.parse_args()
    a.do(a)
