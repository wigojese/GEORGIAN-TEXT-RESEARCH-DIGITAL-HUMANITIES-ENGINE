from pathlib import Path

import pytest

from gtrdh.ingestion import ImportRefused, extract

FIX = Path(__file__).parent.parent / "fixtures"


def test_pages_keep_their_numbers_and_scans_are_detected():
    x = extract(FIX / "mixed.pdf")
    pages = [m for m in x.main.marks if m.kind == "page"]
    assert [m.label for m in pages] == ["1", "2", "3"]
    assert "ვეფხისტყაოსანი" in x.main.text[pages[0].start:pages[0].end]
    assert pages[1].start == pages[1].end
    scanned = [p for p in x.problems if p.code == "scanned-page"]
    assert [p.page for p in scanned] == ["2"]
    assert "მესამე გვერდი" in x.main.text[pages[2].start:pages[2].end]


def test_damaged_pdf_is_refused(tmp_path):
    p = tmp_path / "a.pdf"
    p.write_bytes(b"%PDF-1.7\nbroken")
    with pytest.raises(ImportRefused):
        extract(p)
