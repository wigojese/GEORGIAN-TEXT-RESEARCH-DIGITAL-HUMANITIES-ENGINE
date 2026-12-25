import json

import pytest

from gtrdh.cli import main
from tests.integration.test_study import add, nonce  # noqa: F401  (add is a fixture)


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
    assert run(capsys, "provenance", doc)[0] == 0
    sha = json.loads(run(capsys, "show", doc, "--json")[1])["layers"][0]["file_sha256"]
    assert sha not in run(capsys, "verify")[1]                        # files of other tests lie in other stores and may be reported


@pytest.mark.db
def test_import_refuses_a_record_with_unknown_fields(capsys, dsn, tmp_path, monkeypatch):
    monkeypatch.setenv("GTRDH_DSN", dsn)
    (tmp_path / "a.txt").write_text("ა", encoding="utf-8")
    (tmp_path / "m.yaml").write_text("metadata: {title: {status: known, value: X, source: s}, autor: {status: unknown}}\nrights: {basis: b, checked_on: 2026-12-25}\n")
    code, _, err = run(capsys, "import", tmp_path / "a.txt", "--record", tmp_path / "m.yaml", "--by", "T")
    assert code == 2 and "autor" in err


@pytest.fixture
def imported(capsys, dsn, tmp_path, monkeypatch, record):
    import yaml
    monkeypatch.setenv("GTRDH_DSN", dsn)
    monkeypatch.setenv("GTRDH_STORE", str(tmp_path / "store"))
    monkeypatch.setenv("GTRDH_BY", "Tester")
    run(capsys, "db", "migrate")

    def go(text, **rights):
        import uuid
        p = tmp_path / f"{uuid.uuid4().hex}.txt"
        p.write_text(text, encoding="utf-8")
        record["rights"].update(checked_on="2026-12-25", **rights)
        (tmp_path / "m.yaml").write_text(yaml.safe_dump(record, allow_unicode=True), encoding="utf-8")
        return json.loads(run(capsys, "import", p, "--record", tmp_path / "m.yaml", "--json")[1])["document_id"]
    return go


@pytest.mark.db
def test_from_text_to_counts(capsys, imported, tmp_path):
    import uuid
    d = imported(f"ႣႠ კაცი მოვიდა. და წავიდა კაცი. {uuid.uuid4().hex}", may_show_full=True, may_export_derived=True)
    assert "mkhedruli" in run(capsys, "normalize", d, "--profile", "historical-letters")[1]
    assert "ႣႠ" in run(capsys, "compare", d)[1]
    code, out, err = run(capsys, "tokenize", d, "--period", "old")
    assert code == 0 and "3 sentences" in out, err
    code, out, err = run(capsys, "analyse", "words", "--documents", d, "--json", "--csv", tmp_path / "w.csv")
    r = json.loads(out)
    assert code == 0 and {"word": "და", "count": 2}.items() <= r["tables"]["words"][0].items() and (tmp_path / "w.csv").exists()
    assert "კაცი" in run(capsys, "analyse", "word", "--documents", d, "--set", "word=კაცი")[1]
    assert "same numbers" in run(capsys, "run", "repeat", r["run_id"])[1]
    assert json.loads(run(capsys, "run", "show", r["run_id"])[1])["card"]["limits"]
    out = run(capsys, "concordance", "კაცი", "--documents", d)[1]
    assert out.count("კაცი") >= 2 and "2 " in out
    assert "words" in run(capsys, "show", d)[1] and "georgian-historical" in run(capsys, "show", d)[1]


@pytest.mark.db
def test_corpus_commands(capsys, imported):
    import uuid
    name = f"c{uuid.uuid4().hex[:8]}"
    d = imported(f"კაცი მოვიდა. {name}")
    run(capsys, "tokenize", d, "--period", "modern")
    assert run(capsys, "corpus", "create", name, "--purpose", "p", "--frame", "f")[0] == 0
    assert run(capsys, "corpus", "add", name, d, "--label", "author=X", "--label", "genre=prose")[0] == 0
    assert "author" in run(capsys, "corpus", "freeze", name)[1]
    assert run(capsys, "corpus", "add", name, d)[0] == 2
    assert "author=X" in run(capsys, "corpus", "show", name)[1]
    assert run(capsys, "corpus", "new-version", name)[0] == 0
    code, _, err = run(capsys, "analyse", "style", "--corpus", name, "--corpus-version", "1")
    assert code == 2 and "three texts" in err


@pytest.mark.db
def test_analysis_errors_are_one_line(capsys, imported):
    import uuid
    d = imported(f"კაცი {uuid.uuid4().hex}")
    assert "tokenize" in run(capsys, "analyse", "words", "--documents", d)[2]
    run(capsys, "tokenize", d, "--period", "modern")
    assert "a number" in run(capsys, "analyse", "lexis", "--documents", d, "--set", "window=abc")[2]
    code, _, err = run(capsys, "annotate", d, "--udpipe", "some-model", "--convention", "x")
    assert code == 2 and "external service" in err and err.count("\n") == 1


def test_who_works_must_be_named(capsys, monkeypatch, tmp_path):
    monkeypatch.delenv("GTRDH_BY", raising=False)
    with pytest.raises(SystemExit):
        main(["tokenize", "1", "--period", "old"])
    assert "--by" in capsys.readouterr().err


def test_methods_and_profiles_need_no_database(capsys, tmp_path):
    assert "authorship" in run(capsys, "methods")[1] and "historical-letters" in run(capsys, "profiles")[1]
    f = tmp_path / "t.conllu"
    f.write_text("1\tკაცი\t_\t_\t_\t_\t_\t_\t_\t_\n2\t.\t_\t_\t_\t_\t_\t_\t_\t_\n\n", encoding="utf-8")
    assert json.loads(run(capsys, "borders", f, "--period", "old", "--json")[1])["words"]["f1"] == 1


@pytest.mark.db
def test_reading_a_story_from_the_command_line(capsys, dsn, tmp_path, monkeypatch, record):
    import yaml
    monkeypatch.setenv("GTRDH_DSN", dsn)
    monkeypatch.setenv("GTRDH_STORE", str(tmp_path / "store"))
    monkeypatch.setenv("GTRDH_BY", "Tester")
    (tmp_path / "a.txt").write_text("I\n\nგიორგი მოვიდა.\n\n- სად იყავი? - ჰკითხა ნინომ გიორგის.\n\nII\n\nნინო და გიორგი წავიდნენ. ნინო გიორგის დაა.", encoding="utf-8")
    record["rights"].update(checked_on="2026-12-25", snippet_chars=300, may_export_derived=True)
    (tmp_path / "m.yaml").write_text(yaml.safe_dump(record, allow_unicode=True), encoding="utf-8")
    doc = json.loads(run(capsys, "import", tmp_path / "a.txt", "--record", tmp_path / "m.yaml", "--by", "Tester", "--json")[1])["document_id"]
    assert run(capsys, "tokenize", doc, "--period", "modern", "--by", "Tester")[0] == 0

    def file(name, data):
        (tmp_path / name).write_text(data if isinstance(data, str) else yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        return tmp_path / name

    code, out, err = run(capsys, "units", "template", doc, "--scheme", "tempo")
    assert code == 0 and yaml.safe_load(out)["marks"][1]["start"] > 0, err
    sets = []
    for cut in ("II", "ნინო და"):
        code, out, err = run(capsys, "units", "add", doc, file(f"u{len(sets)}.yaml", {"scheme": "tempo", "guideline": "g", "marks": [{"kind": "scene", "start": 0}, {"kind": "summary", "from": cut}]}), "--json")
        assert code == 0, err
        sets.append(json.loads(out)["set"])
    assert "scene" in run(capsys, "units", "show", sets[0])[1] and str(sets[1]) in run(capsys, "units", "list", doc)[1]
    assert "kappa" in run(capsys, "units", "compare", *sets)[1]

    assert run(capsys, "analyse", "names", "--documents", doc)[0] == 0
    assert "ნინო" in run(capsys, "cast", "template", doc)[1]
    sheet = {"characters": [{"name": "გიორგი"}, {"name": "ნინო"}], "relations": [{"from": "ნინო", "to": "გიორგი", "type": "family", "detail": "და", "passage": "ნინო გიორგის დაა"}]}
    code, out, err = run(capsys, "cast", "add", doc, file("c.yaml", sheet))
    assert code == 0 and "ნინო: 3" in out, err
    rel = json.loads(run(capsys, "cast", "relations", doc, "--json")[1])[0]
    assert rel["passages"][0]["quote"] == "ნინო გიორგის დაა" and run(capsys, "cast", "review", rel["id"], "confirmed")[0] == 0
    code, out, err = run(capsys, "analyse", "network", "--documents", doc, "--set", "min_mentions=1", "--json")
    assert code == 0, err
    assert run(capsys, "draw", json.loads(out)["run_id"], "--out", tmp_path / "n.svg")[0] == 0 and (tmp_path / "n.svg").exists()

    claim = {"statement": "s", "category": "textual_passage", "limitations": "l", "alternatives": "a", "evidence": [{"document": doc, "from": "ნინო გიორგის დაა"}]}
    code, out, err = run(capsys, "claim", "add", file("k.yaml", claim), "--json")
    assert code == 0, err
    k = json.loads(out)["claim"]
    assert run(capsys, "claim", "review", k, "rejected", "--note", "არა")[0] == 0 and "rejected" in run(capsys, "claim", "list", "--document", doc)[1] and "ნინო გიორგის დაა" in run(capsys, "claim", "show", k)[1]
    assert run(capsys, "reading", "queue", doc)[0] == 2                       # no readings yet


def test_a_story_sheet_can_be_printed_for_both_kinds(capsys):
    from gtrdh.stories import build
    for kind in build.KINDS:
        code, out, _ = run(capsys, "story", "template", kind)
        assert code == 0 and f"kind: {kind}" in out


@pytest.mark.db
def test_a_story_is_written_and_never_over_an_old_file(capsys, dsn, tmp_path, monkeypatch, conn, add):  # noqa: F811
    import yaml

    from gtrdh import study
    from tests.unit.test_verse import HIGH, LOW
    monkeypatch.setenv("GTRDH_DSN", dsn)
    d = add("\n\n".join("\n".join(s) for s in ([*LOW[:3], f"მისგან {nonce()} ხელმწიფე"], HIGH)))
    n = study.analyse(conn, "verse", documents=[d], by="T").run_id
    conn.commit()
    sheet, page = tmp_path / "s.yaml", tmp_path / "s.html"
    sheet.write_text(yaml.safe_dump({"kind": "verse", "document": d, "runs": {"verse": n}, "title": "ცდა", "lead": "{stanzas}", "sections": []}, allow_unicode=True), encoding="utf-8")
    assert run(capsys, "story", "write", sheet, "--out", page)[0] == 2 and not page.exists()          # closed text
    assert run(capsys, "story", "write", sheet, "--out", page, "--private")[0] == 0
    first = page.read_bytes()
    assert first.startswith(b"<!DOCTYPE html>") and run(capsys, "story", "write", sheet, "--out", page, "--private")[0] == 2 and page.read_bytes() == first
