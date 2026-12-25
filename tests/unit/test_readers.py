import json
import zipfile

import pytest

from gtrdh.ingestion import ImportRefused, extract


def codes(x):
    return {p.code for p in x.problems}


def spans(layer, kind):
    return [layer.text[m.start:m.end] for m in layer.marks if m.kind == kind]


def write(tmp_path, name, data):
    p = tmp_path / name
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return p


# ---- plain text

def test_txt_is_kept_exactly(tmp_path):
    s = "პირველი ხაზი\r\nმეორე  ხაზი\r\n\r\nახალი აბზაცი\n"
    x = extract(write(tmp_path, "a.txt", s))
    assert x.main.text == s
    assert spans(x.main, "paragraph") == ["პირველი ხაზი\r\nმეორე  ხაზი", "ახალი აბზაცი"]
    assert spans(x.main, "line") == ["პირველი ხაზი", "მეორე  ხაზი", "ახალი აბზაცი"]


def test_txt_utf16_with_mark(tmp_path):
    x = extract(write(tmp_path, "a.txt", "ამბავი".encode("utf-16")))
    assert x.main.text == "ამბავი" and "byte-order-mark" in codes(x)


def test_txt_in_unknown_encoding_is_refused_not_guessed(tmp_path):
    p = write(tmp_path, "a.txt", b"\xc0\xc1\xc2 \xff\xfe\xc0")
    with pytest.raises(ImportRefused, match="UTF-8"):
        extract(p)


def test_txt_encoding_can_be_named(tmp_path):
    x = extract(write(tmp_path, "a.txt", "Предмет".encode("cp1251")), encoding="cp1251")
    assert x.main.text == "Предмет"


def test_binary_named_txt_is_refused(tmp_path):
    with pytest.raises(ImportRefused):
        extract(write(tmp_path, "a.txt", b"ab\x00\x01cd"))


def test_extension_that_lies_is_refused(tmp_path):
    with pytest.raises(ImportRefused, match="content"):
        extract(write(tmp_path, "a.txt", b"%PDF-1.7 rest"))


def test_empty_file_is_refused(tmp_path):
    with pytest.raises(ImportRefused, match="empty"):
        extract(write(tmp_path, "a.txt", b""))


def test_size_limit(tmp_path):
    with pytest.raises(ImportRefused, match="limit"):
        extract(write(tmp_path, "a.txt", b"x" * 100), max_bytes=50)


def test_legacy_text_file_is_only_suspected_until_confirmed(tmp_path):
    s = "es aris Zveli teqsti, romelic SemorCa da romlis avtoric ar aris cnobili, magram Cven viciT misi saxeli. " * 3
    p = write(tmp_path, "a.txt", s)
    x = extract(p)
    assert x.main.text == s and "legacy-georgian-suspected" in codes(x) and len(x.layers) == 1
    y = extract(p, legacy=True)
    assert y.main.text.startswith("ეს არის ძველი ტექსტი")
    assert [(l.layer, l.variant) for l in y.layers] == [("diplomatic", "as_encoded"), ("diplomatic", "default")]
    assert y.layers[0].text == s


# ---- markdown, html, csv, json

def test_markdown_headings(tmp_path):
    x = extract(write(tmp_path, "a.md", "# თავი\n\nტექსტი\n\n## ქვეთავი\n"))
    h = [(m.label, x.main.text[m.start:m.end]) for m in x.main.marks if m.kind == "heading"]
    assert h == [("1", "თავი"), ("2", "ქვეთავი")]


def test_markdown_escapes_are_removed_from_the_read_text_and_kept_beside_it(tmp_path):
    s = "ორ\\-შაბათსა მოვიდა\\!\n\nმეორე"
    x = extract(write(tmp_path, "a.md", s))
    assert x.main.text == "ორ-შაბათსა მოვიდა!\n\nმეორე" and spans(x.main, "paragraph") == ["ორ-შაბათსა მოვიდა!", "მეორე"]
    assert x.layers[0].variant == "as_encoded" and x.layers[0].text == s
    assert "".join(s[a.parent_start:a.parent_end] if a.rule == "copy" else "" for a in x.main.alignment) == x.main.text
    assert [p.count for p in x.problems if p.code == "markdown-escapes"] == [2]


COLLECTION = "ყდის ნარჩენი\n\n# ავტორი\n\n## კრებული\n\n# ელისო\n\nპირველი ამბავი.\n\n## თავი\n\nგაგრძელება.\n\n# გოჩა\n\nმეორე \\- ამბავი.\n"


def test_one_work_of_a_collection(tmp_path):
    p = write(tmp_path, "a.md", COLLECTION)
    x = extract(p, section="ელისო")
    assert x.main.text == "# ელისო\n\nპირველი ამბავი.\n\n## თავი\n\nგაგრძელება.\n\n"
    assert spans(x.main, "heading") == ["ელისო", "თავი"]
    at = x.parameters["section_place"]
    assert COLLECTION[at[0]:at[1]] == x.main.text and x.parameters["section"] == "ელისო"
    assert extract(p, section="#4").parameters["section"] == "თავი"
    assert extract(p, section="გოჩა").main.text == "# გოჩა\n\nმეორე - ამბავი.\n"


def test_a_section_must_exist_once(tmp_path):
    with pytest.raises(ImportRefused, match="გოჩა"):
        extract(write(tmp_path, "a.md", COLLECTION), section="ელგუჯა")
    with pytest.raises(ImportRefused, match="#1, #2"):
        extract(write(tmp_path, "b.md", "# ლექსი\n\nა\n\n# ლექსი\n\nბ\n"), section="ლექსი")
    with pytest.raises(ImportRefused, match="Markdown"):
        extract(write(tmp_path, "c.txt", "ა"), section="ა")


def test_html_blocks_and_skipped_parts(tmp_path):
    x = extract(write(tmp_path, "a.html", "<html><head><title>სათაური</title><meta charset='utf-8'><script>var a=1</script></head>"
                "<body><h1>თავი  პირველი</h1><p>ერთი<br>ორი <i>სა</i>მი</p><style>p{}</style></body></html>"))
    assert x.main.text == "თავი პირველი\nერთი\nორი სამი"
    assert spans(x.main, "heading") == ["თავი პირველი"] and spans(x.main, "paragraph") == ["ერთი\nორი სამი"]
    assert x.hints["title"] == "სათაური"


def test_html_legacy_font_tag(tmp_path):
    x = extract(write(tmp_path, "a.html", "<meta charset='utf-8'><p><font face='AcadNusx'>kaci</font> man</p>"))
    assert x.main.text == "კაცი man"


def test_csv_needs_a_text_column(tmp_path):
    p = write(tmp_path, "a.csv", "id,body,year\n1,ერთი,1900\n2,ორი,1901\n")
    with pytest.raises(ImportRefused, match="id, body, year"):
        extract(p)
    x = extract(p, text_field="body")
    assert spans(x.main, "record") == ["ერთი", "ორი"]
    assert [m.value for m in x.main.marks if m.kind == "record"][0] == {"id": "1", "year": "1900"}


def test_json_records(tmp_path):
    p = write(tmp_path, "a.json", json.dumps([{"text": "ერთი", "n": 1}, {"text": "ორი", "n": 2}], ensure_ascii=False))
    assert spans(extract(p).main, "record") == ["ერთი", "ორი"]


def test_json_record_without_text_is_reported(tmp_path):
    p = write(tmp_path, "a.json", json.dumps([{"text": "ერთი"}, {"other": 1}]))
    assert "record-without-text" in codes(extract(p))


# ---- Word

P = "<w:p>{}</w:p>"
R = "<w:r><w:rPr>{}</w:rPr><w:t xml:space='preserve'>{}</w:t></w:r>"
ACAD = "<w:rFonts w:ascii='AcadNusx' w:hAnsi='AcadNusx'/>"


def test_docx_legacy_runs_are_decoded_and_the_encoded_form_is_kept(make_docx):
    x = extract(make_docx(P.format(R.format(ACAD, "leqsi ") + R.format("", "verse ") + R.format(ACAD, "proza"))))
    raw, main = x.layers
    assert raw.text == "leqsi verse proza" and main.text == "ლექსი verse პროზა"
    assert main.derived_from == "as_encoded"
    assert [(a.start, a.end, a.rule) for a in main.alignment] == [(0, 6, "legacy:AcadNusx"), (6, 12, "copy"), (12, 17, "legacy:AcadNusx")]


def test_docx_font_inherited_from_paragraph_style(make_docx):
    styles = ("<w:style w:type='paragraph' w:styleId='A'><w:rPr>" + ACAD + "</w:rPr></w:style>"
              "<w:style w:type='paragraph' w:styleId='B'><w:basedOn w:val='A'/></w:style>")
    x = extract(make_docx("<w:p><w:pPr><w:pStyle w:val='B'/></w:pPr>" + R.format("", "kaci") + "</w:p>", styles))
    assert x.main.text == "კაცი"


def test_docx_font_from_document_defaults(make_docx):
    styles = "<w:docDefaults><w:rPrDefault><w:rPr>" + ACAD + "</w:rPr></w:rPrDefault></w:docDefaults>"
    assert extract(make_docx(P.format(R.format("", "kaci")), styles)).main.text == "კაცი"


def test_docx_unverified_legacy_font_is_reported_not_decoded(make_docx):
    x = extract(make_docx(P.format(R.format("<w:rFonts w:ascii='LitNusx' w:hAnsi='LitNusx'/>", "kaci"))))
    assert x.main.text == "kaci" and "legacy-font-unverified" in codes(x)


def test_docx_structure_notes_tables_and_symbols(make_docx):
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body = ("<w:p><w:pPr><w:pStyle w:val='H'/></w:pPr>" + R.format("", "თავი") + "</w:p>"
            + P.format(R.format("", "სიტყვა") + "<w:r><w:footnoteReference w:id='2'/></w:r>" + R.format("", " და") + "<w:r><w:br/></w:r>" + R.format("", "ხაზი"))
            + "<w:tbl><w:tr><w:tc>" + P.format(R.format("", "ა")) + "</w:tc><w:tc>" + P.format(R.format("", "ბ")) + "</w:tc></w:tr></w:tbl>"
            + P.format("<w:r><w:sym w:font='Symbol' w:char='F0B3'/></w:r>"))
    styles = "<w:style w:type='paragraph' w:styleId='H'><w:name w:val='heading 1'/></w:style>"
    x = extract(make_docx(body, styles, {"word/footnotes.xml": f"<w:footnotes {ns}><w:footnote w:id='2'><w:p>{R.format('', 'შენიშვნა')}</w:p></w:footnote></w:footnotes>"}))
    assert x.main.text == "თავი\nსიტყვა და\nხაზი\nა\tბ\n\uf0b3"
    assert spans(x.main, "heading") == ["თავი"]
    note = next(m for m in x.main.marks if m.kind == "note")
    assert (note.start, note.end, note.value) == (11, 11, {"text": "შენიშვნა"})
    assert "symbol-font-character" in codes(x)


def test_docx_tracked_deletion_is_left_out_and_reported(make_docx):
    x = extract(make_docx(P.format(R.format("", "აქ") + "<w:del><w:r><w:delText>იქ</w:delText></w:r></w:del>")))
    assert x.main.text == "აქ" and "tracked-changes" in codes(x)


# ---- archives and XML safety

def test_zip_bomb_is_refused(tmp_path):
    p = tmp_path / "b.docx"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"0" * 5_000_000)
    with pytest.raises(ImportRefused, match="limit"):
        extract(p, max_bytes=1_000_000)


def test_xml_external_entity_is_not_read(tmp_path):
    secret = write(tmp_path, "secret.txt", "TOP-SECRET")
    p = write(tmp_path, "a.xml", f'<!DOCTYPE r [<!ENTITY x SYSTEM "file://{secret}">]><r>ა&x;ბ</r>')
    x = extract(p)
    assert "TOP-SECRET" not in x.main.text and "unresolved-entity" in codes(x)


def test_generic_xml_keeps_element_paths(tmp_path):
    x = extract(write(tmp_path, "a.xml", "<r><song n='1'><l>ერთი</l><l>ორი</l></song></r>"))
    assert x.main.text == "ერთი\nორი" and spans(x.main, "element") == ["ერთი", "ორი"]


def test_epub_reads_the_spine_in_order(tmp_path):
    p = tmp_path / "b.epub"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="O/c.opf"/></rootfiles></container>')
        z.writestr("O/c.opf", '<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>წიგნი</dc:title></metadata>'
                   '<manifest><item id="a" href="1.xhtml"/><item id="b" href="2.xhtml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
        z.writestr("O/1.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml"><body><p>მეორე</p></body></html>')
        z.writestr("O/2.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml"><body><p>პირველი</p></body></html>')
    x = extract(p)
    assert x.main.text == "პირველი\nმეორე" and spans(x.main, "chapter") == ["პირველი", "მეორე"] and x.hints["title"] == "წიგნი"


def test_protected_epub_is_refused(tmp_path):
    p = tmp_path / "b.epub"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/rights.xml", "<rights/>")
    with pytest.raises(ImportRefused, match="protect"):
        extract(p)


def test_image_is_accepted_without_text(tmp_path):
    x = extract(write(tmp_path, "a.png", b"\x89PNG\r\n\x1a\n" + b"0" * 20))
    assert x.layers == [] and "image-needs-ocr" in codes(x)


def test_alto_keeps_lines_and_low_confidence(tmp_path):
    x = extract(write(tmp_path, "a.xml", '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page ID="p1" PHYSICAL_IMG_NR="3"><PrintSpace><TextBlock>'
                '<TextLine><String CONTENT="ერთი" WC="0.95"/><SP/><String CONTENT="ორი" WC="0.31"/></TextLine><TextLine><String CONTENT="სამი"/></TextLine></TextBlock></PrintSpace></Page></Layout></alto>'))
    assert x.main.text == "ერთი ორი\nსამი" and x.kind == "alto"
    assert [m.label for m in x.main.marks if m.kind == "page"] == ["3"]
    assert [(x.main.text[m.start:m.end], m.value["confidence"]) for m in x.main.marks if m.kind == "ocr_word"] == [("ერთი", .95), ("ორი", .31)]
