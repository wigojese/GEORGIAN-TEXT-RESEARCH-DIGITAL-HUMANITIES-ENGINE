import pytest

from gtrdh.ingestion import extract

HEAD = ("<teiHeader><fileDesc><titleStmt><title>სათაური</title><author>ავტორი</author></titleStmt><publicationStmt><availability>"
        "<licence target='http://creativecommons.org/licenses/by/4.0/'>CC BY</licence></availability></publicationStmt>"
        "<sourceDesc><msDesc><history><origin><origPlace>ადგილი</origPlace><origDate notBefore='0990' notAfter='1000'>X ს.</origDate></origin></history></msDesc></sourceDesc></fileDesc></teiHeader>")


@pytest.fixture
def tei(tmp_path):
    def build(body, **kw):
        p = tmp_path / "t.xml"
        p.write_text(f'<TEI xmlns="http://www.tei-c.org/ns/1.0">{HEAD}<text><body>{body}</body></text></TEI>', encoding="utf-8")
        return extract(p, **kw)
    return build


def layer(x, name):
    return next(l for l in x.layers if l.layer == name)


def spans(l, kind):
    return [l.text[m.start:m.end] for m in l.marks if m.kind == kind]


def test_diplomatic_shows_the_witness_and_corrected_shows_the_editor(tei):
    x = tei("<ab><expan><abbr>ქ</abbr><ex>რისტ</ex><abbr>ე</abbr></expan> <supplied reason='lost'>შე</supplied>იწყალე</ab>")
    assert layer(x, "diplomatic").text == "ქე იწყალე"
    c = layer(x, "corrected")
    assert c.text == "ქრისტე შეიწყალე" and c.derived_from == "default"
    assert spans(c, "ex") == ["რისტ"] and spans(c, "supplied") == ["შე"]


def test_alignment_points_back_to_the_diplomatic_layer(tei):
    x = tei("<ab>ქ<ex>რისტ</ex>ე <supplied>შე</supplied>იწყალე</ab>")
    d, c = layer(x, "diplomatic"), layer(x, "corrected")
    for a in c.alignment:
        if a.rule == "copy":
            assert c.text[a.start:a.end] == d.text[a.parent_start:a.parent_end]
        else:
            assert a.parent_start == a.parent_end
    assert "".join(c.text[a.start:a.end] for a in c.alignment) == c.text


def test_choice_puts_each_reading_in_its_layer(tei):
    x = tei("<p><choice><sic>კცი</sic><corr>კაცი</corr></choice> მოვიდა</p>")
    assert layer(x, "diplomatic").text == "კცი მოვიდა" and layer(x, "corrected").text == "კაცი მოვიდა"


def test_verse_lines_and_stanza(tei):
    x = tei("<lg><l>პირველი ტაეპი</l><l>მეორე ტაეპი</l></lg>")
    d = layer(x, "diplomatic")
    assert d.text == "პირველი ტაეპი\nმეორე ტაეპი"
    assert spans(d, "verse_line") == ["პირველი ტაეპი", "მეორე ტაეპი"] and spans(d, "stanza") == [d.text]


def test_line_break_inside_a_word_does_not_split_it_silently(tei):
    x = tei("<ab><lb n='1'/>სიტყ<lb n='2' break='no'/>ვა კი</ab>")
    d = layer(x, "diplomatic")
    assert d.text == "სიტყ\nვა კი"
    assert [(m.label, m.value) for m in d.marks if m.kind == "line_break"] == [("1", None), ("2", {"break": "no"})]


def test_gap_note_and_reading_are_marks_not_text(tei):
    x = tei("<p>აქ<gap reason='lost' quantity='3' unit='character'/> <note>შენიშვნა</note><app><lem>კაცი</lem><rdg wit='#B'>კაცმან</rdg></app></p>")
    d = layer(x, "diplomatic")
    assert d.text == "აქ კაცი"
    m = {m.kind: m for m in d.marks}
    assert m["gap"].start == m["gap"].end == 2 and m["gap"].value["quantity"] == "3"
    assert m["note"].value["text"] == "შენიშვნა" and m["reading"].value == {"wit": "#B", "text": "კაცმან"}


def test_only_the_edition_part_of_epidoc_is_text(tei):
    x = tei("<div type='edition'><ab>წარწერა</ab></div><div type='commentary'><p>კომენტარი</p></div><div type='translation'><p>text</p></div>")
    assert layer(x, "diplomatic").text == "წარწერა"
    assert "tei-part-not-imported" in {p.code for p in x.problems}


def test_no_corrected_layer_without_editorial_change(tei):
    assert [l.layer for l in tei("<p>ტექსტი</p>").layers] == ["diplomatic"]


def test_header_gives_hints_only(tei):
    h = tei("<p>ა</p>").hints
    assert h["title"] == "სათაური" and h["author"] == "ავტორი" and "by/4.0" in h["license"]
    assert h["geographic_origin"] == "ადგილი" and h["composition_date"] == "X ს. (0990 to 1000)"


def test_unknown_elements_are_listed(tei):
    assert any(p.code == "tei-element-not-interpreted" and "metamark" in p.message for p in tei("<p>ა<metamark>*</metamark></p>").problems)


def test_alignment_holds_for_every_kind_of_editorial_mark(tei):
    x = tei("<p>ა <supplied>ბ</supplied> გ <del>დ</del> ე <sic>ვ</sic><corr>ზ</corr> თ<ex>ი</ex>კ\n <lb/>ლ<lb break='no'/>მ</p><p><supplied>ნ</supplied></p><p>ო</p>")
    d, c = layer(x, "diplomatic"), layer(x, "corrected")
    assert (d.text, c.text) == ("ა გ დ ე ვ თკ\nლ\nმ\nო", "ა ბ გ ე ზ თიკ\nლ\nმ\nნ\nო")
    end = parent_end = 0
    for a in c.alignment:
        assert (a.start, a.parent_start) == (end, parent_end)
        end, parent_end = a.end, a.parent_end
        if a.rule == "copy":
            assert c.text[a.start:a.end] == d.text[a.parent_start:a.parent_end]
    assert (end, parent_end) == (len(c.text), len(d.text))


def test_alignment_holds_when_a_line_end_is_trimmed_in_one_layer_only(tei):
    x = tei("<ab>ლოცვა<lb/><supplied>სა</supplied></ab>")
    d, c = layer(x, "diplomatic"), layer(x, "corrected")
    assert (d.text, c.text) == ("ლოცვა", "ლოცვა\nსა")
    assert [(a.start, a.end, a.parent_start, a.parent_end, a.rule) for a in c.alignment] == [(0, 5, 0, 5, "copy"), (5, 8, 5, 5, "editor")]
