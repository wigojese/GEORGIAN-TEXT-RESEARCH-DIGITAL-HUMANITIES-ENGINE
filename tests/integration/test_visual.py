"""The visual engine on finished runs: data, saved versions, deletion, rights, export and the page."""
import json
import re

import psycopg
import pytest
import yaml

from gtrdh import deletion, study
from gtrdh.characters import cast
from gtrdh.runs import Refused
from gtrdh.visual import adapters, compose, publish, saved, spec
from tests.integration.test_app import web  # noqa: F401
from tests.integration.test_themes import add  # noqa: F401
from tests.unit.test_reuse import QUOTE, invented

pytestmark = pytest.mark.db
PARTS = ["ავთანდილ წავიდა და ტარიელ ნახა.", "ავთანდილ და ტარიელ ერთად დარჩნენ.", "თინათინ მარტო იჯდა.", "ტარიელ და ავთანდილ თინათინს ელოდნენ."]


@pytest.fixture
def poem(conn, add):  # noqa: F811
    d = add("I\n\n" + "\n\n".join(PARTS[:2]) + "\n\nII\n\n" + "\n\n".join(PARTS[2:]), may_export_derived=True)
    cast.add(conn, d, {"characters": [{"name": n, "forms": [], "titles": []} for n in ("ავთანდილ", "ტარიელ", "თინათინ")], "relations": []}, by="T")
    return d, study.analyse(conn, "network", documents=[d], by="T", params={"min_mentions": 1}).run_id


def view(run, **k):
    return spec.View(**{"title": "ვინ როდის", "form": "falls", "runs": [run], **k})


def story(v, **k):
    return spec.Story(**{"title": "ამბავი", "question": "რა ჩანს?", "introduction": "შესავალი", "limitations": ["ერთი ტექსტი"], "sections": [{"kind": "travel", "title": "გზა", "view": v}, {"kind": "steps", "title": "ნაბიჯი", "view": v, "steps": [{"text": "ერთი", "state": {"who": 0}}]}], **k})


def test_characters_come_with_the_places_of_the_run(conn, poem):
    d, run = poem
    got = adapters.data(conn, [run])
    x = got["data"]
    assert got["family"] == "characters" and got["forms"] == ["levels", "falls", "matrix"] and x["names"][0] in ("ავთანდილ", "ტარიელ") and sorted(x["mentions"]) == [2, 3, 3]
    assert len(x["places"]) == sum(x["mentions"])
    words = adapters.passages(conn, adapters.places(got))
    for who, a, b, k in x["places"]:
        place = next(w for w in words if [w["start"], w["end"]] == x["paragraphs"][k])
        assert place["text"][a - place["from"]:b - place["from"]].startswith(x["names"][who])
    stored = next(r for r in study.show_run(conn, run)["results"]["pairs"] if set(r["pair"]) == {"ავთანდილ", "ტარიელ"})
    assert next(p for p in x["pairs"] if {x["names"][p[0]], x["names"][p[1]]} == {"ავთანდილ", "ტარიელ"})[2:] == [stored["together"], stored["expected"], stored["p"]]


def test_style_words_and_echoes(conn, add):  # noqa: F811
    import random
    r = random.Random(5)
    make = lambda extra="": add(" ".join(invented(r, 400)()) + " აწ აწ კაცი " + extra)
    docs = [make(" ".join(QUOTE) if not isinstance(QUOTE, str) else QUOTE) for _ in range(2)] + [make()]
    got = adapters.data(conn, [study.analyse(conn, "style", documents=docs, by="T").run_id])
    x = got["data"]
    assert len(x["distances"]) == 3 and [t["document"] for t in x["texts"]] == docs or sorted(t["document"] for t in x["texts"]) == docs
    if "counts" in x:
        for t, row in zip(x["texts"], x["counts"]):
            told = dict(zip(x["words"], row))
            assert told.get("აწ", 2) == 2
    runs = [study.analyse(conn, "word", documents=docs, by="T", params={"word": w}).run_id for w in ("აწ", "კაცი")]
    x = adapters.data(conn, runs)["data"]
    assert [w["word"] for w in x["words"]] == ["აწ", "კაცი"] and x["counts"][0] == [2, 2, 2]
    other = study.analyse(conn, "word", documents=docs[:2], by="T", params={"word": "გული"}).run_id
    with pytest.raises(Refused, match="different texts"):
        adapters.data(conn, [runs[0], other])
    with pytest.raises(Refused, match="once"):
        adapters.data(conn, [runs[0], runs[0]])
    got = adapters.data(conn, [study.analyse(conn, "reuse", documents=docs, by="T").run_id])
    x = got["data"]
    p = x["passages"][0]
    here, there = adapters.passages(conn, [(x["document"], p["start"], p["end"]), (x["texts"][p["text"]]["document"], p["from"], p["to"])])
    assert p["marks"] and p["other_marks"] and here["text"][:5] == there["text"][:5]


def test_a_view_is_held_against_its_run(conn, poem, add):  # noqa: F811
    d, run = poem
    full = spec.describe(view(run, state={"who": 1}), spec.check(conn, view(run, state={"who": 1})))
    assert full["analysis_run_id"] == [run] and full["document_ids"] == [d] and full["filters"] == {"unit": None, "who": 1} and full["uncertainty_information"]["hides"]
    for bad, why in ((view(run, form="matrix", state={"with": 9}), "no with 9"), (view(run, form="bodies"), "cannot show run"), (view(run, groups=[{"name": "ა", "members": ["ფატმან"]}]), "ფატმან")):
        with pytest.raises(Refused, match=why):
            spec.check(conn, bad)
    with pytest.raises(Refused, match="follow the scroll"):
        spec.check_story(conn, story(view(run, form="matrix")))


def test_versions_stay_and_only_the_newest_can_be_changed(conn, poem):
    _, run = poem
    first = saved.save_view(conn, view(run), by="ანა")
    second = saved.save_view(conn, view(run, state={"who": 0}), by="ანა", replaces=first)
    assert saved.view(conn, first)["newer"] == second and saved.view(conn, first)["view"].state == {}
    assert next(v for v in saved.listing(conn)["views"] if v["id"] == second)["earlier"] == [first]
    with pytest.raises(Refused, match="already changed"):
        saved.save_view(conn, view(run), by="ანა", replaces=first)
    with pytest.raises(Refused, match="who does this"):
        saved.save_view(conn, view(run), by=" ")
    with pytest.raises(psycopg.Error):
        conn.execute("UPDATE visualization SET title='სხვა' WHERE id=%s", (first,))
    conn.rollback()


def test_a_deleted_text_takes_its_views_and_stories_with_it(conn, store, poem, add):  # noqa: F811
    d, run = poem
    first = saved.save_view(conn, view(run), by="T")
    second = saved.save_view(conn, view(run, state={"who": 0}), by="T", replaces=first)
    n = saved.save_story(conn, story(second), by="T")
    p = deletion.plan(conn, d)
    assert p["views"] == [first, second] and p["stories"] == [n]
    deletion.delete(conn, store, d, by="T", reason="withdrawn")
    assert conn.execute("SELECT count(*) FROM visualization WHERE id = ANY(%s)", ([first, second],)).fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM visual_story WHERE id=%s", (n,)).fetchone()[0] == 0


def test_an_exported_story_holds_only_what_the_rights_allow(conn, add, tmp_path):  # noqa: F811
    long = "ავთანდილ იდგა. " + "სიტყვა მოსდევდა სიტყვას. " * 40
    d = add(long + "\n\nტარიელ და ავთანდილ დარჩნენ.", may_show_full=False, may_export_derived=False, snippet_chars=60)
    cast.add(conn, d, {"characters": [{"name": n, "forms": [], "titles": []} for n in ("ავთანდილ", "ტარიელ")], "relations": []}, by="T")
    run = study.analyse(conn, "network", documents=[d], by="T", params={"min_mentions": 1}).run_id
    with pytest.raises(Refused, match="does not allow the export"):
        publish.write(conn, tmp_path / "x", story=story(view(run)))
    assert not (tmp_path / "x").exists()
    own = publish.write(conn, tmp_path / "own", story=story(view(run)), private=True)
    data = json.loads((tmp_path / "own/data.json").read_text(encoding="utf-8"))
    assert data["private"] and max(len(p[2]) for p in data["passages"].values()) > 200
    assert {"index.html", "alone.js", "visual.css", "google-sans.woff2", "OFL-google-sans.txt", "LICENSE-d3.txt"} <= {f.name for f in own}
    with pytest.raises(Refused, match="not empty"):
        publish.write(conn, tmp_path / "own", story=story(view(run)), private=True)
    assert all(len(p["text"]) <= 63 for p in adapters.passages(conn, adapters.places(adapters.data(conn, [run]))))


def test_the_page_saves_opens_and_explains(web, conn, poem):  # noqa: F811
    _, run = poem
    c = web()
    assert set(c.get("/api/start").json()["visual"]["families"]) == {"characters", "style", "words", "echoes"}
    for name, kind in (("studio.js", "javascript"), ("visual.css", "css"), ("google-sans.woff2", "font/woff2"), ("d3.min.js", "javascript")):
        r = c.get(f"/static/{name}")
        assert r.status_code == 200 and kind in r.headers["content-type"], name
    got = c.get("/api/visual/data", params={"run": run}).json()
    assert c.post("/api/visual/passages", json={"places": [[got["data"]["document"], *got["data"]["paragraphs"][0]]]}).json()[0]["text"]
    n = c.post("/api/visual/views", json={"view": view(run).model_dump()}).json()["view"]
    kept = c.get(f"/api/visual/views/{n}").json()
    assert kept["by"] == "ანა" and kept["description"]["visualization_type"] == "falls" and kept["view"]["runs"] == [run]
    sheet = {"title": "ამბავი", "question": "რა?", "introduction": "შესავალი", "limitations": ["ერთი"], "sections": [{"kind": "explore", "title": "ხედი", "text": None, "view": n}]}
    s = c.post("/api/visual/stories", json={"text": yaml.safe_dump(sheet, allow_unicode=True)}).json()["story"]
    opened = c.get(f"/api/visual/stories/{s}").json()
    assert opened["story"]["sections"][0]["view"]["form"] == "falls" and list(opened["data"]) == [str(run)] and yaml.safe_load(opened["sheet"])["sections"][0]["view"] == n
    assert {x["id"] for x in c.get("/api/visual/saved").json()["stories"]} >= {s}
    r = c.post("/api/visual/stories", json={"text": "title: ამბავი\nsections: []\n"})
    assert r.status_code == 400 and "შესავალი" in r.json()["message"] and not re.search(r"[a-z]{4}", r.json()["message"])
    assert c.get("/api/visual/data", params={"run": 10**9}).status_code == 400


def test_the_command_line_keeps_lists_and_exports(conn, poem, dsn, tmp_path, monkeypatch, capsys):
    from gtrdh import cli
    monkeypatch.setenv("GTRDH_DSN", dsn)
    p = tmp_path / "ხედი.yaml"
    p.write_text(yaml.safe_dump(view(poem[1]).model_dump(), allow_unicode=True), encoding="utf-8")
    cli.main(["visual", "save", str(p), "--by", "T"])
    n = capsys.readouterr().out.split()[-1]
    cli.main(["visual", "list"])
    assert f"view {n}: ვინ როდის, falls" in capsys.readouterr().out
    cli.main(["visual", "export", "--view", n, "--out", str(tmp_path / "გარეთ")])
    assert (tmp_path / "გარეთ/index.html").exists()


# ---------- openings, comparison, parts that are left out ----------
def test_a_story_opens_with_material_compares_and_leaves_parts_out(conn, poem):
    _, run = poem
    two = view(run, form="matrix", beside={"title": "ხაზები", "form": "falls", "runs": [run]})
    s = story(view(run), opening={"kind": "picture", "view": view(run, form="levels")})
    s = s.model_copy(update={"sections": [*s.sections, spec.Section(kind="explore", title="ორი", view=two), spec.Section(kind="text", title="მონახაზი", text="არ არის მზად", hidden=True)]})
    body, got = publish.opened(conn, s)
    assert [x["title"] for x in body["sections"]] == ["გზა", "ნაბიჯი", "ორი"] and body["opening"]["view"]["form"] == "levels" and str(run) in got
    assert spec.describe(two, spec.check(conn, two))["compared_with"]
    with pytest.raises(Refused, match="no unit"):
        spec.check(conn, view(run, beside={"title": "ხ", "form": "falls", "runs": [run], "state": {"unit": 99}}))
    with pytest.raises(ValueError):
        view(run, beside=two.model_dump())


# ---------- proposals ----------
def changed(p, i, **k):
    return p.model_copy(update={"sections": [s.model_copy(update=k) if j == i else s for j, s in enumerate(p.sections)]})


def test_a_draft_rests_on_facts_and_a_false_one_is_caught(conn, poem):
    _, run = poem
    p, known = compose.draft(conn, [run])
    known, all_ = compose.facts(conn, [run])
    clean = compose.review(conn, p, known, all_)
    assert not clean["general"] and not any(clean["sections"]) and {f["kind"] for f in known} == {"result", "limit"}
    bad = compose.review(conn, changed(p, 0, text="აქ 471 სახელია და წერია „ეს სიტყვები არსად არ წერია“."), known, all_)["sections"][0]
    assert any("471" in x for x in bad) and any("quotation" in x for x in bad)
    assert not compose.review(conn, changed(p, 0, text="„ავთანდილ წავიდა და ტარიელ ნახა“"), known, all_)["sections"][0]
    assert "no fact f999" in compose.review(conn, changed(p, 0, evidence=["f999"]), known, all_)["sections"][0][0]
    assert any(compose.review(conn, changed(p, 0, form="falls", runs=[run], state={"unit": 99}, kind="explore", steps=[]), known, all_)["sections"][0])
    assert "outside its brief" in compose.review(conn, changed(p, 0, runs=[run + 999]), known, all_)["sections"][0][0]


def test_a_brief_holds_numbers_and_names_but_no_passage(conn, poem):
    _, run = poem
    text, known, _ = compose.brief(conn, [run])
    assert "ავთანდილ" in text and all(f["says"] in text for f in known) and not any(x in text for x in PARTS)
    assert compose.read("აი:\n```json\n" + compose.draft(conn, [run])[0].model_dump_json() + "\n```").version == 1
    with pytest.raises(Refused, match="not JSON"):
        compose.read("{")


def test_nothing_becomes_a_story_before_a_person_decides(conn, poem):
    _, run = poem
    p, _ = compose.draft(conn, [run])
    n = compose.save(conn, changed(p, 0, text="აქ 471 სახელია."), [run], maker="მოდელი", by="T")
    mine = compose.story_of(compose.get(conn, n)["proposal"], n)
    yes = ["accepted"] * len(p.sections)
    with pytest.raises(Refused, match="proposal"):
        saved.save_story(conn, mine, by="T")
    with pytest.raises(Refused, match="Decide about every"):
        compose.decide(conn, n, mine, yes[1:], by="T")
    with pytest.raises(Refused, match="do not agree"):
        compose.decide(conn, n, mine, ["rejected", *yes[1:]], by="T")
    with pytest.raises(Refused, match="471"):
        compose.decide(conn, n, mine, yes, by="T")
    fixed = mine.model_copy(update={"sections": [*mine.sections[1:-1], mine.sections[0].model_copy(update={"text": "ჩემი ტექსტი."})]})
    k = compose.decide(conn, n, fixed, [*yes[:-1], "rejected"], by="T")
    kept = conn.execute("SELECT decisions FROM visual_decision WHERE visual_story_id=%s", (k,)).fetchone()[0]
    assert kept["sections"][0] == "edited" and kept["sections"][-1] == "rejected" and kept["order"][-1] == 0
    assert saved.story(conn, k)["story"].proposal == n and compose.get(conn, n)["stories"] == [k]
    again = saved.save_story(conn, fixed.model_copy(update={"title": "სხვა", "proposal": n}), by="T", replaces=k)
    assert again > k
    with pytest.raises(psycopg.Error):
        conn.execute("UPDATE visual_proposal SET title='სხვა' WHERE id=%s", (n,))
    conn.rollback()


def test_a_deleted_text_takes_its_proposals_with_it(conn, store, poem):
    d, run = poem
    n = compose.save(conn, compose.draft(conn, [run])[0], [run], maker="გ", by="T")
    compose.decide(conn, n, compose.story_of(compose.get(conn, n)["proposal"], n), ["accepted"] * len(compose.get(conn, n)["proposal"].sections), by="T")
    deletion.delete(conn, store, d, by="T", reason="withdrawn")
    assert conn.execute("SELECT count(*) FROM visual_proposal WHERE id=%s", (n,)).fetchone()[0] == 0


def test_the_page_can_look_export_describe_and_decide(web, conn, poem):  # noqa: F811
    import io
    import zipfile
    _, run = poem
    c = web()
    conn.commit()
    s = story(view(run)).model_dump()
    look = c.post("/api/visual/preview", json={"story": s})
    assert look.status_code == 200 and look.json()["story"]["title"] == "ამბავი"
    assert c.post("/api/visual/describe", json={"view": view(run).model_dump()}).json()["analysis_run_id"] == [run]
    n = c.post("/api/visual/stories", json={"story": s}).json()["story"]
    pack = c.get(f"/api/visual/export?story={n}")
    names = set(zipfile.ZipFile(io.BytesIO(pack.content)).namelist())
    assert {"index.html", "data.json"} <= names and not names & {"editor.js", "studio.js", "export.js"}
    assert c.get("/api/visual/export").status_code == 400
    assert c.post("/api/visual/directions", json={"runs": [run]}).json()[0]["direction"]
    made = c.post("/api/visual/draft", json={"runs": [run]}).json()["proposal"]
    x = c.get(f"/api/visual/proposals/{made}").json()
    assert not x["faults"]["general"] and x["maker"].startswith("gtrdh")
    done = c.post(f"/api/visual/proposals/{made}/story", json={"story": x["sheet"], "decisions": ["accepted"] * len(x["proposal"]["sections"])})
    assert done.status_code == 200 and c.get(f"/api/visual/stories/{done.json()['story']}").json()["raw"]["proposal"] == made
    assert c.post("/api/visual/proposals", json={"text": "{", "runs": [run], "maker": "მ"}).status_code == 400
