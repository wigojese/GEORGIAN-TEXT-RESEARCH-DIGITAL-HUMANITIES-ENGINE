import json
import re

import pytest

from gtrdh import study
from gtrdh.characters import cast
from gtrdh.runs import Refused
from gtrdh.stories import build
from gtrdh.themes import lists
from tests.integration.test_study import add, nonce  # noqa: F401  (add is a fixture)
from tests.unit.test_verse import HIGH, LOW

pytestmark = pytest.mark.db


@pytest.fixture
def poem(conn, add):  # noqa: F811
    stanzas = [LOW, HIGH, LOW, HIGH, HIGH]                     # the last one stands twice
    d = add("ამბავი\n\n" + "\n\n".join(f"{min(i, 3) + 1}\n" + "\n".join(s) for i, s in enumerate(stanzas[:2] + [[*LOW[:3], f"მისგან {nonce()} ხელმწიფე"], HIGH[::-1], HIGH[::-1]])), title="პოემა </script>", may_export_derived=True, may_show_full=True)
    cast.add(conn, d, {"characters": [{"name": "ავთანდილ", "forms": [], "titles": []}], "relations": []}, by="T")
    n = lists.add(conn, {"name": "სია", "guideline": "ცდა", "entries": [{"name": "სიხარული", "kind": "motif", "words": ["სიხარულ*"], "not": [], "meaning": "x"}]}, by="T")
    return {"kind": "verse", "document": d, "runs": {"verse": study.analyse(conn, "verse", documents=[d], by="T").run_id, "characters": study.analyse(conn, "characters", documents=[d], by="T").run_id,
            "themes": study.analyse(conn, "themes", documents=[d], by="T", params={"list": n}).run_id},
            "title": "ცდა", "lead": "სულ {stanzas} სტროფი", "steps": [{"scene": "kinds", "text": "{high} და {low}, {name:ავთანდილ}, {word:სიხარული}"}]}


def data(html):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)[1])


def test_a_story_of_a_poem_takes_its_numbers_from_the_runs_and_a_doubled_stanza_once(conn, poem):
    html = build.write(conn, poem)
    d = data(html)
    assert len(d["stanzas"]) == 4 and d["doubled"] == 1 and "სულ 4 სტროფი" in html
    assert d["steps"][0]["text"] == "2 და 2, 2, 2" and [s["k"] for s in d["stanzas"]] == ["low", "high", "low", "high"]
    assert d["stanzas"][1]["who"] == [0] and d["stanzas"][0]["who"] == [] and d["stanzas"][0]["chapter"] == 0
    assert set(d["runs"]) == {"verse", "characters", "themes"}


def test_lines_are_woven_from_the_syllables_of_their_words(conn, poem):
    poem["steps"] = [{"scene": "borders", "text": "{lines_once}; {high:border:4}"}]
    d = data(build.write(conn, poem))
    assert build._weave(LOW[0]) == d["stanzas"][0]["w"][0] and sum(map(int, d["stanzas"][0]["w"][0])) == 16
    assert d["steps"][0]["text"] == "16; 100" and d["values"]["high:border:16"] == 100
    assert d["values"]["low:border:4"] <= 25                   # one low line of the fixture holds a word made by lot
    assert d["values"]["high:odd"] < d["values"]["low:odd"]


def test_a_story_loads_nothing_from_outside_and_a_title_cannot_break_out(conn, poem):
    html = build.write(conn, {**poem, "title": "ა</script><b>"})
    assert not re.search(r'(?:src|href)="https?:|url\(["\']?https?:|@import', html) and "<b>" not in html.split("<style>")[0]
    assert data(html)["title"] == "ა</script><b>"


def test_a_number_that_no_run_gave_is_refused(conn, poem):
    poem["steps"][0]["text"] = "{tears}"
    with pytest.raises(Refused, match="tears"):
        build.write(conn, poem)


def test_a_closed_text_is_shown_only_privately(conn, poem):
    conn.execute("UPDATE rights_record SET may_export_derived=false WHERE id=(SELECT rights_id FROM document WHERE id=%s)", (poem["document"],))
    with pytest.raises(Refused, match="--private"):
        build.write(conn, poem)
    assert "პირადი" in build.write(conn, poem, private=True)


def test_runs_must_belong_to_the_text(conn, poem, add):  # noqa: F811
    with pytest.raises(Refused, match="does not read document"):
        build.write(conn, {**poem, "document": add("სხვა ტექსტი. " + nonce())})


def test_a_story_of_prose_shows_speech_and_silence_along_the_text(conn, add):  # noqa: F811
    d = add("I\n\n" + "სიჩუმე იდგა მინდორზე და არავინ ამბობდა არაფერს. " * 8 + "\n\nII\n\n" + "\n\n".join("– მოვიდა ელისო? – ჰკითხა კაცმა." for _ in range(9)) + "\n\n" + nonce(), may_export_derived=True, may_show_full=True)
    cast.add(conn, d, {"characters": [{"name": "ელისო", "forms": [], "titles": []}], "relations": []}, by="T")
    runs = {c: study.analyse(conn, c, documents=[d], by="T").run_id for c in ("speech", "narrative", "characters")}
    html = build.write(conn, {"kind": "voices", "document": d, "runs": runs, "title": "ხმა", "lead": "{words} სიტყვა", "steps": [{"scene": "chapter:1", "text": "{chapter:1:speech}% და {chapter:2:turns} რეპლიკა, {name:ელისო}"}]})
    v = data(html)
    assert v["steps"][0]["text"] == "0% და 9 რეპლიკა, 9"
    assert [c["title"] for c in v["chapters"]] == ["I", "II"] and len(v["speech"]) == 9 and len(v["mentions"]) == 9
    assert v["speech"][0][0] >= v["chapters"][1]["from"]


def test_quotations_of_a_closed_prose_text_end_with_a_whole_word(conn, add):  # noqa: F811
    d = add("I\n\n– მოვიდა ელისო და დარჩა აქ.\n\nII\n\nმერე სიჩუმე იდგა. " + nonce(), may_export_derived=True, may_show_full=False, snippet_chars=12)
    runs = {c: study.analyse(conn, c, documents=[d], by="T").run_id for c in ("speech", "narrative")}
    sheet = {"kind": "voices", "document": d, "runs": runs, "steps": [{"scene": "chapter:2"}, {"scene": "all"}, {"scene": "sentences", "at": 1}]}
    v = data(build.write(conn, sheet))
    a, b, text, cuts = next(p for p in v["paragraphs"] if p[3])
    assert len(text) <= 12 and [text[x:y] for x, y in cuts] == ["მოვიდა"] and b - a == 5
    assert len(v["letters"]) == v["words"] and v["letters"][a] == 6
    assert [s["at"] for s in v["steps"]] == [2, 2, 1]
    with pytest.raises(Refused, match="no chapter 7"):
        build.write(conn, {**sheet, "steps": [{"scene": "all", "at": 7}]})
