import json

import pytest
import yaml

from gtrdh import study
from gtrdh.app import sections
from gtrdh.app.server import create
from tests.integration.test_themes import add  # noqa: F401

pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

pytestmark = pytest.mark.db
TEXT = "ერთი კაცი იყო სოფელში. კაცი ტყეში წავიდა და გული ეტკინა.\nგული ტიროდა, კაცი დუმდა. სოფელში კაცი აღარ დაბრუნებულა."
OPEN = {"may_show_full": True, "may_export_derived": True}


@pytest.fixture
def web(dsn, store):
    def go(**kw):
        app = create(dsn=dsn, store=store, by="ანა", token="t0ken", **kw)
        c = TestClient(app, base_url="http://127.0.0.1:8017", headers={"origin": "http://127.0.0.1:8017"})
        assert c.get("/", params={"key": "t0ken"}).status_code == 200
        return c
    return go


def test_nobody_enters_without_the_key_or_from_another_site(dsn, store):
    c = TestClient(create(dsn=dsn, store=store, by="ანა", token="t0ken"), base_url="http://127.0.0.1:8017")
    assert c.get("/api/start").status_code == 403 and c.get("/", params={"key": "wrong"}).status_code == 403
    assert c.get("/", params={"key": "t0ken"}).status_code == 200 and c.get("/api/start").status_code == 200
    assert c.get("/api/start", headers={"host": "evil.example"}).status_code == 403
    for origin in ("http://evil.example", "null", None):
        assert c.post("/api/analyse", json={"method": "words", "documents": [1]}, headers={"origin": origin} if origin else {}).status_code == 403


def test_pages_forbid_foreign_scripts_and_the_files_are_only_those_of_the_program(web):
    c = web()
    csp = c.get("/").headers["content-security-policy"]
    assert "default-src 'self'" in csp and "unsafe-inline" not in csp.split("script-src")[-1].split(";")[0]
    for bad in ("/static/../server.py", "/static/%2e%2e/server.py", "/static/..%2fserver.py"):
        assert c.get(bad).status_code == 404


def test_all_29_sections_exist_and_name_only_real_methods(web):
    s = web().get("/api/start").json()
    assert len(s["sections"]) == 29 and len({x["id"] for x in s["sections"]}) == 29
    for x in s["sections"]:
        assert set(x["methods"]) <= set(study.ANALYSES) and x["title"] and x["intro"]
        assert x["methods"] or x["page"] or x["missing"], x["id"]
    assert set(study.ANALYSES) == {m for x in s["sections"] for m in x["methods"]}
    assert set(s["methods"]) == set(study.ANALYSES) and len(sections.AREAS) == 9 and {x["area"] for x in s["sections"]} == set(sections.AREAS)


def test_reading_a_word_leads_to_its_places(web, conn, add):  # noqa: F811
    d, c = add(TEXT, **OPEN), web()
    t = c.get(f"/api/documents/{d}/text").json()
    assert [p["text"] for p in t["paragraphs"]][:2] == TEXT.split("\n") and t["pages"] == 1
    a, b = t["paragraphs"][0]["words"][1]
    assert TEXT[a:b] == "კაცი"
    x = c.get(f"/api/documents/{d}/at", params={"start": a, "end": b}).json()
    assert x["kind"] == "word" and x["count"] == 4 and x["words"] == 1 and [p[0] for p in x["places"]] == [i for i in range(len(TEXT)) if TEXT.startswith("კაცი", i)]
    assert x["sentence"][0] == 0
    y = c.get(f"/api/documents/{d}/at", params={"start": TEXT.index("სოფელში კაცი"), "end": TEXT.index(" აღარ")}).json()
    assert y["kind"] == "phrase" and y["count"] == 1 and y["words"] == 2
    z = c.get(f"/api/documents/{d}/at", params={"start": 0, "end": TEXT.index("\n")}).json()
    assert z["kind"] == "passage" and z["words"] == 10
    assert c.get(f"/api/documents/{d}/at", params={"start": 5, "end": 5}).status_code == 400


def test_a_long_text_comes_in_pages_and_a_place_finds_its_page(web, add):  # noqa: F811
    text = "\n".join(f"აბზაცი {i} " + "სიტყვა " * 60 for i in range(80)).strip()
    d, c = add(text, **OPEN), web()
    first = c.get(f"/api/documents/{d}/text").json()
    assert first["pages"] > 2 and first["page"] == 1
    at = text.index("აბზაცი 70")
    late = c.get(f"/api/documents/{d}/text", params={"at": at}).json()
    assert late["page"] > 2 and any(p["start"] == at for p in late["paragraphs"])
    n, whole = first["pages"], []
    for i in range(1, n + 1):
        whole += [p["text"] for p in c.get(f"/api/documents/{d}/text", params={"page": i}).json()["paragraphs"]]
    assert "\n".join(whole).startswith(text)          # the helper adds a line of its own


def test_the_rights_record_rules_the_reader_unless_the_owner_reads_an_own_copy(web, add):  # noqa: F811
    d = add(TEXT, may_show_full=False, snippet_chars=20)
    r = web().get(f"/api/documents/{d}/text")
    assert r.status_code == 200 and r.json()["closed"] and "paragraphs" not in r.json()
    assert web(own_copies=True).get(f"/api/documents/{d}/text").json()["paragraphs"]


def test_an_analysis_is_run_shown_drawn_and_exported(web, add):  # noqa: F811
    d, c = add(TEXT, **OPEN), web()
    r = c.post("/api/analyse", json={"method": "word", "documents": [d], "params": {"word": "კაცი"}})
    n = r.json()["run"]
    x = c.get(f"/api/runs/{n}").json()
    assert x["facts"][0] and x["tables"][0]["rows"] and x["figures"][0]["svg"].startswith("<svg") and x["limits"] and x["by"] == "ანა" and x["may_export"]
    assert [y["run"] for y in c.get("/api/runs", params={"document": d}).json()] == [n]
    assert "კაცი" in c.get(f"/api/runs/{n}/file/csv").text or "ტექსტი" in c.get(f"/api/runs/{n}/file/csv").text
    assert c.get(f"/api/runs/{n}/file/svg", params={"picture": "places"}).text.startswith("<svg")
    assert c.post(f"/api/runs/{n}/repeat").json()["same"] is True
    assert c.post("/api/analyse", json={"method": "word", "documents": [d], "params": {"word": ""}}).status_code == 400
    assert c.post("/api/analyse", json={"method": "nothing", "documents": [d]}).status_code == 400


def test_closed_texts_give_no_files(web, add):  # noqa: F811
    d, c = add(TEXT), web()
    n = c.post("/api/analyse", json={"method": "words", "documents": [d]}).json()["run"]
    assert not c.get(f"/api/runs/{n}").json()["may_export"]
    assert c.get(f"/api/runs/{n}/file/csv").status_code == 400 and c.get(f"/api/documents/{d}/tei").status_code == 400


def test_a_file_is_looked_at_and_imported_with_a_source_for_every_statement(web, conn):
    c, up = web(), {"file": ("../../ცუდი სახელი.txt", "ახალი ტექსტი სოფელზე.".encode(), "text/plain")}
    x = c.post("/api/inspect", files=up).json()
    assert x["characters"] == 21 and x["text"].startswith("ახალი")
    rec = {"metadata": {"title": {"status": "known", "value": "სოფელზე", "source": "ტესტი"}}, "rights": {"basis": "საკუთარი", "checked_on": "2026-12-25", "may_store": True, "may_show_full": True}}
    r = c.post("/api/import", files=up, data={"record": json.dumps(rec), "period": "modern"})
    d = r.json()["document"]
    assert conn.execute("SELECT f.original_name FROM source_file f JOIN document_version v ON v.source_file_id=f.id WHERE v.document_id=%s", (d,)).fetchone()[0] == "ცუდი სახელი.txt"
    assert c.get(f"/api/documents/{d}/text").json()["paragraphs"][0]["words"]
    del rec["metadata"]["title"]["source"]
    assert c.post("/api/import", files=up, data={"record": json.dumps(rec), "period": "modern"}).status_code == 400


def test_too_large_and_unknown_files_are_refused(web):
    c = web(max_upload=100)
    assert c.post("/api/inspect", files={"file": ("a.txt", b"x" * 5000, "text/plain")}).status_code == 413
    assert web().post("/api/inspect", files={"file": ("a.exe", b"MZ", "application/x")}).status_code == 400


def test_statements_corpora_and_sheets_are_stored_under_the_name_of_the_person(web, conn, add):  # noqa: F811
    d, e, c = add(TEXT, **OPEN), add(TEXT + " კიდევ.", **OPEN), web()
    assert c.post(f"/api/documents/{d}/metadata", json={"genre": {"status": "known", "value": "ზღაპარი", "source": "ტესტი"}}).status_code == 200
    assert next(m for m in c.get(f"/api/documents/{d}").json()["metadata"] if m["field"] == "genre")["value"] == "ზღაპარი"
    name = f"კორპუსი{d}"
    assert c.post("/api/corpora", json={"name": name, "purpose": "ტესტი", "frame": "ტესტი"}).status_code == 200
    assert c.post(f"/api/corpora/{name}/texts", json={"documents": [d, e], "labels": {"author": "ა"}}).status_code == 200
    assert c.post(f"/api/corpora/{name}/freeze").json()["texts"] == 2
    s = yaml.safe_dump({"name": "ა", "guideline": "ტესტი", "entries": [{"name": "გული", "words": ["გულ*"]}]}, allow_unicode=True)
    assert "entries" in c.get("/api/sheets/themes").json()["template"]
    n = c.post("/api/sheets/themes", json={"text": s}).json()["number"]
    assert conn.execute("SELECT a.preferred_name FROM analysis_run r JOIN agent a ON a.id=r.started_by WHERE r.id=%s", (n,)).fetchone()[0] == "ანა"
    assert c.post("/api/sheets/themes", json={"text": "name: [x"}).status_code == 400 and c.post("/api/sheets/other", json={"text": s}).status_code == 404
    r = c.post("/api/analyse", json={"method": "themes", "documents": [d], "params": {"list": n}}).json()["run"]
    a = TEXT.index("გული")
    assert c.get(f"/api/documents/{d}/at", params={"start": a, "end": a + 4}).json()["themes"][0]["entry"] == "გული" and r


def test_a_report_leaves_as_a_file(web, conn, add):  # noqa: F811
    d, c = add(TEXT, **OPEN), web()
    n = c.post("/api/analyse", json={"method": "words", "documents": [d]}).json()["run"]
    r = c.post("/api/report", json={"sheet": {"title": "ა", "question": "ბ", "documents": [d], "runs": [n]}, "format": "docx", "private": False})
    assert r.status_code == 200 and r.content[:2] == b"PK" and "attachment" in r.headers["content-disposition"]
    v = c.post("/api/report", json={"sheet": {"title": "ა", "question": "ბ", "documents": [d], "runs": [n]}, "format": "view", "private": False}).json()
    assert len(v["sections"]) == 14 and v["missing"] and "<svg" in v["html"]
    assert c.post("/api/report", json={"sheet": {"title": "ა"}, "format": "html", "private": False}).status_code == 400


def test_home_and_reference_pages(web, add):  # noqa: F811
    d, c = add(TEXT, **OPEN), web()
    h = c.get("/api/home").json()
    assert h["documents"] >= 1 and h["words"] >= 1
    assert any(x["id"] == d for x in c.get("/api/documents").json())
    assert len(c.get("/api/bibliography").json()) > 200 and all(x["status"] for x in c.get("/api/bibliography").json())
    k = c.get("/api/concordance", params={"word": "კაცი", "documents": d}).json()
    assert k["total"] == 4 and k["lines"][0]["match"] == "კაცი"


def test_a_failed_analysis_says_why_in_georgian_on_its_own_page(web, add):  # noqa: F811
    a, b, c = (add(TEXT, **OPEN) for _ in range(3))
    w = web()
    w.post("/api/analyse", json={"method": "style", "documents": [a, b, c], "params": {"sample": 5000}})
    last = w.get("/api/runs").json()[0]
    assert last["status"] == "failed"
    page = w.get(f"/api/runs/{last['run']}").json()
    assert page["error"] == last["error"] and "Refused" not in page["error"] and "სიტყვაზე ნაკლებია" in page["error"]
