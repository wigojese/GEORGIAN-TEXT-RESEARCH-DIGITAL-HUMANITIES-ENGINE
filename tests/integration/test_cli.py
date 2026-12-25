import json

import pytest

from gtrdh.cli import main


def run(capsys, *args):
    code = main([str(a) for a in args])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_inspect_needs_no_database(capsys, tmp_path, monkeypatch):
    monkeypatch.setenv("GTRDH_DSN", "host=nowhere.invalid")
    p = tmp_path / "a.txt"
    p.write_text("ერთი ორი.\n\nსამი.", encoding="utf-8")
    code, out, _ = run(capsys, "inspect", p, "--json")
    d = json.loads(out)
    assert code == 0 and d["layers"][0]["characters"] == 16 and d["scripts"] == {"mkhedruli": 11} and d["marks"]["paragraph"] == 2


def test_refusal_is_one_clear_line_and_exit_code_2(capsys, tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes(b"")
    code, out, err = run(capsys, "inspect", p)
    assert code == 2 and out == "" and err.strip().count("\n") == 0 and "empty" in err


def test_template(capsys):
    assert "composition_date" in run(capsys, "metadata", "template")[1]


@pytest.mark.db
def test_whole_path(capsys, dsn, tmp_path, monkeypatch, record):
    import yaml
    monkeypatch.setenv("GTRDH_DSN", dsn)
    monkeypatch.setenv("GTRDH_STORE", str(tmp_path / "store"))
    (tmp_path / "a.txt").write_text("გზა ბოლომდე.", encoding="utf-8")
    record["rights"]["checked_on"] = "2026-12-25"
    (tmp_path / "m.yaml").write_text(yaml.safe_dump(record, allow_unicode=True), encoding="utf-8")
    assert run(capsys, "db", "migrate")[0] == 0
    code, out, err = run(capsys, "import", tmp_path / "a.txt", "--record", tmp_path / "m.yaml", "--by", "Tester", "--json")
    assert code == 0, err
    doc = json.loads(out)["document_id"]
    assert "გზა ბოლომდე." not in run(capsys, "show", doc)[1]          # rights record does not allow showing the text
    assert run(capsys, "text", doc)[0] == 2
    assert str(doc) in run(capsys, "list")[1]
    assert run(capsys, "original", doc, "--out", tmp_path / "back.txt")[0] == 0
    assert (tmp_path / "back.txt").read_bytes() == (tmp_path / "a.txt").read_bytes()
    assert run(capsys, "provenance", doc)[0] == 0 and run(capsys, "verify")[0] == 0


@pytest.mark.db
def test_import_refuses_a_record_with_unknown_fields(capsys, dsn, tmp_path, monkeypatch):
    monkeypatch.setenv("GTRDH_DSN", dsn)
    (tmp_path / "a.txt").write_text("ა", encoding="utf-8")
    (tmp_path / "m.yaml").write_text("metadata: {title: {status: known, value: X, source: s}, autor: {status: unknown}}\nrights: {basis: b, checked_on: 2026-12-25}\n")
    code, _, err = run(capsys, "import", tmp_path / "a.txt", "--record", tmp_path / "m.yaml", "--by", "T")
    assert code == 2 and "autor" in err
