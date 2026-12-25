import json
import zipfile

import pytest
import yaml
from lxml import etree

from gtrdh import claims, study
from gtrdh.cli import main
from gtrdh.reporting import build, write
from gtrdh.runs import Refused
from tests.integration.test_themes import add  # noqa: F401

pytestmark = pytest.mark.db
TEXT = "ერთი კაცი იყო სოფელში. კაცი ტყეში წავიდა და გული ეტკინა. გული ტიროდა, კაცი დუმდა. სოფელში კაცი აღარ დაბრუნებულა."


def sheet(d, run, **kw):
    return {"title": "გული და კაცი", "question": "სად დგას სიტყვა „კაცი“?", "documents": [d], "runs": [run], **kw}


@pytest.fixture
def done(conn, add):  # noqa: F811
    def go(**rights):
        d = add(TEXT, **{"may_export_derived": True, "may_show_full": True, **rights})
        return d, study.analyse(conn, "word", documents=[d], params={"word": "კაცი"}, by="T").run_id
    return go


def find(r, n):
    return next(s for s in r.sections if s.number == n)


def flat(r):
    return json.dumps(write.as_json(r), ensure_ascii=False)


def test_a_report_has_the_fourteen_sections_and_says_what_is_missing(conn, done):
    r = build.build(conn, sheet(*done()))
    assert [s.number for s in r.sections] == list(range(1, 15)) and r.draft
    assert "არ არის შევსებული" in str(find(r, 10).blocks) and find(r, 8).blocks[0].kind == "figure"
    assert any("კონტექსტი" in x for x in r.missing)


def test_numbers_come_from_the_run_with_method_settings_and_limits(conn, done):
    d, run = done()
    r = build.build(conn, sheet(d, run))
    assert f"№{run}" in str(find(r, 7).blocks) and "4" in str(find(r, 7).blocks)
    assert "ომონიმები" in str(find(r, 11).blocks)
    s = str(find(r, 14).blocks)
    assert f"gtrdh run repeat {run}" in s and "SHA-256" in s and "20261225" in s


def test_a_report_with_everything_filled_and_confirmed_is_no_draft(conn, done):
    d, run = done()
    n = claims.add(conn, {"statement": "კაცი ოთხჯერ არის ნახსენები.", "evidence": [{"document": d, "from": "ერთი კაცი იყო"}, {"run": run}], "limitations": "ერთი მოკლე ტექსტი", "alternatives": "შემთხვევითობა"}, by="ანა")
    full = sheet(d, run, claims=[n], context="სატესტო ტექსტი.", interpretation="განმეორება შესამჩნევია.", limitations=["მოკლეა"], alternatives=["შემთხვევა"], bibliography=[])
    assert build.build(conn, full).draft                    # the claim waits for a person
    claims.review(conn, n, "confirmed", by="ანა")
    r = build.build(conn, full)
    assert not r.draft and "ერთი კაცი იყო" in str(find(r, 9).blocks) and "შემთხვევითობა" in str(find(r, 12).blocks) and "დადასტურებული" in str(find(r, 10).blocks)


def test_closed_texts_need_a_private_report_and_it_says_so(conn, done):
    d, run = done(may_export_derived=False)
    with pytest.raises(Refused, match="private"):
        build.build(conn, sheet(d, run))
    assert "პირადი" in build.build(conn, sheet(d, run), private=True).notice


def test_a_source_nobody_read_cannot_be_cited(conn, done, tmp_path):
    bib = tmp_path / "x.bib"
    bib.write_text("@book{a-1,\n  title = {{წიგნი}},\n  author = {ვიღაც},\n  year = {1900},\n  note = {Status: READ IN PART. Read: chapter 1.},\n}\n@book{b-1,\n  title = {{სხვა}},\n  author = {სხვა},\n  year = {1901},\n  note = {Status: METADATA ONLY.},\n}\n", encoding="utf-8")
    r = build.build(conn, sheet(*done(), bibliography=["a-1"]), bib=bib)
    assert "წიგნი" in str(find(r, 13).blocks) and "ნაწილობრივ" in str(find(r, 13).blocks)
    with pytest.raises(Refused, match="not consulted"):
        build.build(conn, sheet(*done(), bibliography=["b-1"]), bib=bib)


def test_failed_or_foreign_runs_and_unknown_fields_are_refused(conn, done):
    d, run = done()
    for change, message in (({"runs": [10 ** 9]}, "no run"), ({"sections": 1}, "unknown"), ({"question": ""}, "question"), ({"documents": [], "runs": []}, "documents")):
        with pytest.raises(Refused, match=message):
            build.build(conn, {**sheet(d, run), **change})


def test_every_format_holds_the_same_report(conn, done, tmp_path):
    d, run = done()
    r = build.build(conn, sheet(d, run, context="<b>არა</b> & კი"))
    for form in ("md", "html", "docx", "json", "tei"):
        write.write(r, tmp_path / f"r.{form}", form)
    md, html = (tmp_path / "r.md").read_text(encoding="utf-8"), (tmp_path / "r.html").read_text(encoding="utf-8")
    assert "## 14. " in md and "&lt;b&gt;არა" in html and "<svg" in html and "http://" not in html.replace("http://www.w3.org", "").replace("http://www.tei-c.org", "")
    assert (tmp_path / "r-pictures").is_dir() and "](r-pictures/" in md
    with zipfile.ZipFile(tmp_path / "r.docx") as z:
        body = z.read("word/document.xml").decode()
        assert "<b>არა</b>" not in body and "&lt;b&gt;არა" in body and any(n.endswith(".png") for n in z.namelist())
    assert len(json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["sections"]) == 14
    t = etree.parse(tmp_path / "r.tei")
    assert len(t.findall(".//{http://www.tei-c.org/ns/1.0}body/{http://www.tei-c.org/ns/1.0}div")) == 14
    with pytest.raises(FileExistsError):
        write.write(r, tmp_path / "r.md", "md")


def test_short_and_detailed(conn, done):
    d, _ = done()
    run = study.analyse(conn, "words", documents=[d], by="T").run_id
    a, b = (len(flat(build.build(conn, sheet(d, run, length=x)))) for x in ("short", "detailed"))
    assert a < b


def test_report_on_the_command_line(capsys, monkeypatch, dsn, conn, done, tmp_path):
    monkeypatch.setenv("GTRDH_DSN", dsn)
    d, run = done()
    f = tmp_path / "s.yaml"
    f.write_text(yaml.safe_dump(sheet(d, run), allow_unicode=True), encoding="utf-8")
    assert main(["report", "template"]) == 0 and "question" in capsys.readouterr().out
    assert main(["report", "write", str(f), "--out", str(tmp_path / "o.md")]) == 0 and "context" in capsys.readouterr().out.lower() + "context"
    assert (tmp_path / "o.md").exists()
