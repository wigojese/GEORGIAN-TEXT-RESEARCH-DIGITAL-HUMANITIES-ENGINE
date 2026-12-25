import random

import pytest
from lxml import etree

from gtrdh.editing import collate, tei
from gtrdh.ingestion import ImportRefused, extract
from gtrdh.ingestion.model import Mark
from tests.unit.test_reuse import invented

NS = {"t": "http://www.tei-c.org/ns/1.0"}
META = {"title": "სათაური", "statements": []}


def back(tmp_path, data, **kw):
    p = tmp_path / "x.xml"
    p.write_bytes(data)
    return extract(p, **kw)


def seen(layer):
    return sorted((m.kind, m.start, m.end, m.label, tuple(sorted((m.value or {}).items()))) for m in layer.marks)


SOURCES = {
    "epidoc": "<ab><lb n='1'/><expan><abbr>ქ</abbr><ex>რისტ</ex><abbr>ე</abbr></expan> <supplied reason='lost'>შე</supplied>იწყალე<lb n='2' break='no'/>თ <gap reason='lost' extent='3' unit='character'/> <unclear>სული</unclear> მისი</ab>",
    "verse": "<div type='poem' n='1'><head>სათაური</head><lg><l n='1'>პირველი სტრიქონი</l><l n='2'>მეორე <hi rend='bold'>სტრიქონი</hi></l></lg><lg><l>მესამე</l></lg></div>",
    "prose": "<div><head>თავი</head><p>კაცი <persName ref='#a'>გიორგი</persName> მოვიდა<note place='foot'>შენიშვნა</note>.</p><p>თქვა: <del rend='x'>არა</del><add>კი</add>.</p><pb n='2'/><p>ბოლო</p></div>",
    "choice": "<p><choice><sic>კცი</sic><corr>კაცი</corr></choice> მოვიდა <choice><orig>ჳ</orig><reg>უ</reg></choice></p>"}


@pytest.mark.parametrize("name", SOURCES)
def test_what_was_read_from_tei_is_written_and_read_again(tmp_path, name):
    x = back(tmp_path, f'<TEI xmlns="{NS["t"]}"><text><body>{SOURCES[name]}</body></text></TEI>'.encode())
    d = x.main
    c = next((l for l in x.layers if l.layer == "corrected"), None)
    y = back(tmp_path, tei.document(META, d.text, d.marks, c and (c.text, c.marks, c.alignment), from_tei=True))
    assert [l.text for l in y.layers] == [l.text for l in x.layers]
    for a, b in zip(x.layers, y.layers):
        assert seen(a) == seen(b)


def test_plain_text_becomes_divisions_and_paragraphs(tmp_path):
    text = "შესავალი\n\nთავი I\nპირველი აბზაცი.\nმეორე სტრიქონი.\n\nთავი II\nმეორე აბზაცი < & >"
    h = [Mark("heading", 10, 16, "1"), Mark("heading", 50, 57, "1"), Mark("paragraph", 17, 48)]
    assert text[50:57] == "თავი II" and text[17:48].endswith("სტრიქონი.")
    data = tei.document(META, text, h, None)
    root = etree.fromstring(data)
    assert [e.text for e in root.iterfind(".//t:div/t:head", NS)] == ["თავი I", "თავი II"] and len(root.findall(".//t:p/t:lb", NS)) == 1
    assert back(tmp_path, data).main.text == "\n".join(l for l in text.split("\n") if l)


def test_a_normalized_layer_stands_beside_the_source(tmp_path):
    from gtrdh.preprocessing import normalize, profiles
    text = "ჵ ჴელმწიფეო, მოვედ სახიდ თჳსა"
    n = normalize.apply(text, profiles.BUILT_IN["old-search"])
    y = back(tmp_path, tei.document(META, text, [], (n.text, [], n.alignment), layer="normalized"))
    assert [l.text for l in y.layers] == [text, n.text]


def test_marks_that_cross_are_joined_pieces(tmp_path):
    text = "ერთი ორი სამი ოთხი"
    data = tei.document(META, text, [Mark("persName", 0, 8, None, {"ref": "#a"}), Mark("hi", 5, 13)], None, from_tei=True)
    root = etree.fromstring(data)
    parts = root.findall(".//t:hi", NS)
    assert "".join("".join(p.itertext()) for p in parts) == "ორი სამი" and parts[0].get("next") == "#" + parts[1].get("{http://www.w3.org/XML/1998/namespace}id")
    assert back(tmp_path, data).main.text == text


def witnesses():
    rng, text = random.Random(9), invented(random.Random(9), 800)()[:500]
    vary = lambda p: [x for w in text if rng.random() > p for x in ([w] if rng.random() > p else [w + "ა"] if rng.random() > 0.5 else [w, "ხოლო"])]
    return {"A": text, "B": vary(0.05), "C": vary(0.08)[100:300], "D": text[:200] + text[260:]}


def test_each_witness_is_read_back_from_the_apparatus(tmp_path):
    w = witnesses()
    bodies, places = {}, {}
    for s, words in w.items():
        out, places[s], at = [], [], 0
        for i, x in enumerate(words):
            sep = "" if not i else ",\n" if s == "A" and i % 40 == 0 else " "
            out.append(sep + x)
            places[s].append((at + len(sep), at + len(sep) + len(x)))
            at += len(sep) + len(x)
        bodies[s] = "".join(out)
    r = collate.collate(w)
    data = tei.apparatus(META, r, bodies, places, {s: {"title": s} for s in w}, lead="A")
    for s in w:
        got = back(tmp_path, data, section=s).main.text
        assert got.replace(",", " ").split() == w[s], s
    with pytest.raises(ImportRefused, match="A, B, C, D"):
        back(tmp_path, data, section="E")
    plain = back(tmp_path, data)
    assert plain.hints["witnesses"] == "A, B, C, D"


def test_a_reading_without_lemma_is_not_lost_silently(tmp_path):
    x = back(tmp_path, f'<TEI xmlns="{NS["t"]}"><text><body><p>ერთი <app><rdg wit="#A">ორი</rdg><rdg wit="#B">სამი</rdg></app></p></body></text></TEI>'.encode())
    assert "tei-apparatus-without-text" in {p.code for p in x.problems}


def test_a_witness_that_the_apparatus_does_not_name_follows_the_lemma(tmp_path):
    src = f'<TEI xmlns="{NS["t"]}"><teiHeader><fileDesc><sourceDesc><listWit><witness xml:id="A"/><witness xml:id="B"/></listWit></sourceDesc></fileDesc></teiHeader><text><body><p>ერთი <app><lem>ორი</lem><rdg wit="#B">სამი</rdg></app> ოთხი</p></body></text></TEI>'.encode()
    a, b = back(tmp_path, src, section="A"), back(tmp_path, src, section="B")
    assert (a.main.text, b.main.text) == ("ერთი ორი ოთხი", "ერთი სამი ოთხი")
    assert [p.count for p in a.problems if p.code == "tei-witness-silent"] == [1]
