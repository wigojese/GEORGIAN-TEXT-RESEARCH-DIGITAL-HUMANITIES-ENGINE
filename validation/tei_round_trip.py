"""Read TEI files, write them, read them again: are both texts and all marks the same? With a schema, are the written files valid?

Usage: python validation/tei_round_trip.py FOLDER [tei_all.rng]
"""
import sys
import tempfile
from collections import Counter
from pathlib import Path

from lxml import etree

from gtrdh.editing import tei
from gtrdh.ingestion import ImportRefused, extract


def marks(layer):
    return Counter((m.kind, m.start, m.end, m.label, str(sorted((m.value or {}).items()))) for m in layer.marks)


def main(folder, schema=None):
    rng = schema and etree.RelaxNG(etree.parse(schema))
    count, why = Counter(), Counter()
    out = Path(tempfile.mkdtemp()) / "x.xml"
    for p in sorted(Path(folder).rglob("*.xml")):
        try:
            x = extract(p)
        except ImportRefused:
            count["refused by the reader"] += 1
            continue
        if not x.main.text.strip():
            count["without text"] += 1
            continue
        c = next((l for l in x.layers if l.layer == "corrected"), None)
        out.write_bytes(tei.document({"title": x.hints.get("title") or p.stem, "statements": []}, x.main.text, x.main.marks, c and (c.text, c.marks, c.alignment), from_tei=True))
        y = extract(out)
        count["files"] += 1
        same = [l.text for l in x.layers] == [l.text for l in y.layers]
        count["same text"] += same
        if same:
            count["same marks"] += all(marks(a) == marks(b) for a, b in zip(x.layers, y.layers))
            for a, b in zip(x.layers, y.layers):
                why.update("lost " + k[0] for k in marks(a) - marks(b))
                why.update("new " + k[0] for k in marks(b) - marks(a))
        else:
            print("text differs:", p.name)
        if rng:
            ok = rng.validate(etree.parse(out))
            count["valid"] += ok
            if not ok:
                why.update("schema: " + e.message[:110] for e in list(rng.error_log)[:1])
                src = rng.validate(etree.parse(str(p)))
                count["not valid, source valid" if src else "not valid, source also not"] += 1
    print(dict(count))
    for k, n in why.most_common(15):
        print(n, k)


if __name__ == "__main__":
    main(*sys.argv[1:])
