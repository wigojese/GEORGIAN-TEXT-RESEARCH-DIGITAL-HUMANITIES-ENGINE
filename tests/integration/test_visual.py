"""The visual engine on finished runs: data, saved versions, deletion, rights, export and the page."""
import json
import re

import psycopg
import pytest
import yaml

from gtrdh import deletion, study
from gtrdh.characters import cast
from gtrdh.runs import Refused
from gtrdh.visual import adapters, publish, saved, spec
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
    assert got["family"] == "characters" and got["forms"] == ["falls", "matrix"] and x["names"][0] in ("ავთანდილ", "ტარიელ") and sorted(x["mentions"]) == [2, 3, 3]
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
