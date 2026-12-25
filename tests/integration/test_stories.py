import random
import re

import pytest

from gtrdh import study
from gtrdh.characters import cast
from gtrdh.runs import Refused
from gtrdh.stories import build, figures
from gtrdh.themes import lists
from tests.integration.test_study import add, nonce  # noqa: F401  (add is a fixture)
from tests.unit.test_reuse import QUOTE, invented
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
            "title": "ცდა", "lead": "სულ {stanzas} სტროფი", "sections": [{"figure": "kinds", "title": "აღმოჩნდა", "text": "{high} და {low}, {name:ავთანდილ}, {word:სიხარული:units}"}]}


@pytest.fixture
def prose(conn, add):  # noqa: F811
    talk = "\n\n".join("– მოვიდა ელისო და ვაჟია? – ჰკითხა კაცმა." for _ in range(9))
    d = add("I\n\n" + "სიჩუმე იდგა მინდორზე და არავინ ამბობდა არაფერს. " * 8 + "\n\nII\n\n" + talk + "\n\nბოლოს ელისო წავიდა. " + nonce(), may_export_derived=True, may_show_full=False, snippet_chars=24)
    cast.add(conn, d, {"characters": [{"name": "ელისო", "forms": [], "titles": []}, {"name": "ვაჟია", "forms": [], "titles": []}], "relations": []}, by="T")
    runs = {c: study.analyse(conn, c, documents=[d], by="T").run_id for c in ("speech", "narrative", "characters")}
    return {"kind": "prose", "document": d, "runs": runs, "lead": "{words} სიტყვა", "sections": [{"figure": "speech", "title": "ხმა", "text": "{chapter:1:speech}% და {chapter:2:turns}"}]}


def with_(sheet, **section):
    return {**sheet, "sections": [{"title": "აღმოჩნდა", **section}]}


def test_numbers_come_from_the_runs_and_a_doubled_stanza_counts_once(conn, poem):
    html = build.write(conn, poem)
    assert "სულ 4 სტროფი" in html and "<p>2 და 2, 2, 2</p>" in html and html.count('width="6"') == 4
    assert '<li><a href="#s1">აღმოჩნდა</a></li>' in html and 'id="s1"' in html


def test_rhythm_and_word_borders(conn, poem):
    html = build.write(conn, with_(poem, figure="borders", text="{high:border:4}; {high:border:16}"))
    assert "<p>100; 100</p>" in html
    html = build.write(conn, with_(poem, figure="rhythm", examples=[1, 2]))
    assert html.index("დაბალი შაირი, სტროფი 1") < html.index("მაღალი შაირი, სტროფი 2")
    assert sum(map(int, re.findall(r"</b>(\d+)</span>", html))) == 32           # two lines of sixteen syllables
    with pytest.raises(Refused, match="no stanza 77"):
        build.write(conn, with_(poem, figure="rhythm", examples=[77]))


def test_every_figure_of_a_poem_is_drawn(conn, poem):
    for name in ("presence", "ties", "along"):
        assert "ავთანდილ" in build.write(conn, with_(poem, figure=name, show=["ავთანდილ"]))


def test_a_page_loads_nothing_from_outside_and_a_title_cannot_break_out(conn, poem):
    html = build.write(conn, {**poem, "title": "ა</title><b>", "sections": [{"title": "<img src=x>", "text": "<script>"}]})
    assert not re.search(r'(?:src|href)="https?:|url\(["\']?https?:|@import', html)
    assert "<b>" not in html.split("<style>")[0] and "<img" not in html and html.count("<script>") == 1
    with pytest.raises(Refused, match="colour"):
        build.write(conn, {**poem, "colour": "red;}"})


def test_what_no_run_gives_is_refused(conn, poem):
    for section, message in (({"text": "{tears}"}, "tears"), ({"figure": "speech"}, "Unknown figure"), ({"figure": "ties", "show": ["ტარიელ"]}, "ტარიელ"), ({"figure": "nearest"}, "a run of: style"),
                             ({"figure": "shared"}, "a run of: reuse"), ({"figure": "habits"}, "a run of: authorship"), ({"title": ""}, "needs a title")):
        with pytest.raises(Refused, match=message):
            build.write(conn, with_(poem, **section))


def test_a_closed_text_is_shown_only_privately(conn, poem):
    conn.execute("UPDATE rights_record SET may_export_derived=false WHERE id=(SELECT rights_id FROM document WHERE id=%s)", (poem["document"],))
    with pytest.raises(Refused, match="--private"):
        build.write(conn, poem)
    assert "პირადი" in build.write(conn, poem, private=True)


def test_runs_must_belong_to_the_text(conn, poem, add):  # noqa: F811
    with pytest.raises(Refused, match="does not read document"):
        build.write(conn, {**poem, "document": add("სხვა ტექსტი. " + nonce())})


def test_prose_shows_who_speaks_and_who_stands_together(conn, prose):
    html = build.write(conn, prose)
    assert "<p>0% და 9</p>" in html
    html = build.write(conn, with_(prose, figure="ties", show=["ელისო", "ვაჟია"], text="{tie:ელისო+ვაჟია}, {name:ელისო}, {name:ვაჟია:1}"))
    assert "<p>9, 10, 0</p>" in html and "ელისო: ვაჟია 9." in html


def test_quotations_stay_within_the_rights_record(conn, prose):
    show = lambda words: build.write(conn, with_(prose, figure="quotes", items=[{"find": words, "label": "ბოლო"}]))
    assert "<p>ბოლოს ელისო წავიდა</p><cite>თავი II</cite>" in show("ბოლოს ელისო წავიდა")
    with pytest.raises(Refused, match="24 letters"):
        show("სიჩუმე იდგა მინდორზე და არავინ ამბობდა")
    with pytest.raises(Refused, match="not in the text"):
        show("ვეფხვი")


def test_figures_that_compare_with_a_corpus(conn, add):  # noqa: F811
    text = invented(random.Random(4), 700)
    pieces = [text(), text(), text()]
    quote = [QUOTE, QUOTE, []]                        # the third text does not have it
    ids = [add("I\n\n" + " ".join(p[:300] + q + p[300:]) + ".\n\nII\n\nბოლოს წავიდა. " + " ".join(p[:40]) + ".", title=t, may_export_derived=True, may_show_full=True) for p, q, t in zip(pieces, quote, ("ერთი", "ორი", "სამი"), strict=True)]
    runs = {c: study.analyse(conn, c, documents=[ids[0]], by="T").run_id for c in ("speech", "narrative")} | {c: study.analyse(conn, c, documents=ids, by="T").run_id for c in ("style", "reuse")}
    sheet = {"kind": "prose", "document": ids[0], "runs": runs}
    assert build.write(conn, with_(sheet, figure="nearest", by="text", text="{texts}")).count('class="dots') == 2
    assert "<p>1</p>" in build.write(conn, with_(sheet, figure="shared", text="{shared:ორი}"))
    html = build.write(conn, with_(sheet, figure="parallels", pairs=[{"find": QUOTE[3], "in": "ორი"}]))
    assert f"<b>{QUOTE[3]}</b> <b>{QUOTE[4]}</b>" in html and "<cite>ორი</cite>" in html
    with pytest.raises(Refused, match="no passage"):
        build.write(conn, with_(sheet, figure="parallels", pairs=[{"find": "ბოლოს წავიდა", "in": "ორი"}]))


def test_a_long_quotation_ends_with_a_whole_word():
    assert figures.cut("მოვიდა ელისო\nდა დარჩა", 100) == "მოვიდა ელისო / და დარჩა"
    assert figures.cut("მოვიდა ელისო და დარჩა", 15) == "მოვიდა ელისო…"
