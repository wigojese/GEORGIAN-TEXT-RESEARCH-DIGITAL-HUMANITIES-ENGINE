import json
import re
import subprocess
from pathlib import Path

import pytest
from lxml import etree

from gtrdh import charts

S = "{http://www.w3.org/2000/svg}"


def marks(fig):
    root = etree.fromstring(fig.svg.encode())
    return [e for e in root.iter() if e.get("data-tip")]


def text(fig):
    return " ".join(etree.fromstring(fig.svg.encode()).itertext())


def one(code, results, name):
    figs = {f.id: f for f in charts.figures(code, results)}
    assert name in figs, list(figs)
    f = figs[name]
    assert f.title and f.note
    return f


WORDS = {"facts": {"words": 10}, "words": [{"word": f"სიტყვა{i}", "count": 90 - i, "per_10k": float(900 - 10 * i)} for i in range(60)]}


def test_long_lists_are_cut_and_the_picture_says_so():
    f = one("words", WORDS, "frequent")
    assert len(marks(f)) == 25 and "25" in f.note and "60" in f.note


def test_bars_are_proportional_to_the_values():
    f = one("words", WORDS, "frequent")
    w = [float(re.search(r"H([\d.]+)", m.find(f"{S}path").get("d"))[1]) for m in marks(f)]
    x0 = float(re.search(r"M([\d.]+)", marks(f)[0].find(f"{S}path").get("d"))[1])
    # The path runs to the rounded corner, 4 units before the end.
    assert (w[20] + 4 - x0) / (w[0] + 4 - x0) == pytest.approx(700 / 900, abs=0.01)


def test_text_in_a_picture_is_escaped():
    f = one("words", {"facts": {}, "words": [{"word": "<script>&", "count": 1, "per_10k": 1.0}]}, "frequent")
    assert "<script>" not in f.svg and "<script>&" in text(f)


def test_places_of_a_word_lead_back_to_the_text():
    r = {"facts": {"word": "გული"}, "by_text": [{"document": 7, "title": "ა", "count": 2, "words": 100, "per_10k": 200.0, "period": "new", "places": [5, 90]}, {"document": 8, "title": "ბ", "count": 0, "words": 50, "per_10k": 0.0, "period": "old", "places": []}]}
    m = marks(one("word", r, "by_text"))
    assert [x.get("data-doc") for x in m] == ["7", "8"]
    strip = marks(one("word", r, "places"))
    assert [(x.get("data-doc"), x.get("data-at")) for x in strip] == [("7", "5"), ("7", "90")]


def test_a_tree_keeps_every_text_and_its_distances():
    r = {"facts": {"tree": "((1_ა:0.2,2_ბ:0.2):0.3,3_გ:0.5);"}, "texts": [{"document": d, "title": t, "words": 1, "labels": {"author": a}, "x": x, "y": 0.0} for d, t, a, x in ((1, "ა", "X", 0.0), (2, "ბ", "X", 0.1), (3, "გ", "Y", 2.0))]}
    f = one("style", r, "tree")
    assert [m.get("data-doc") for m in marks(f) if m.get("data-doc")] == ["1", "2", "3"]


def test_a_map_of_texts_uses_colour_for_three_groups_at_most():
    rows = [{"document": i, "title": str(i), "words": 9, "labels": {"author": f"ავტორი{i % 5}"}, "x": float(i), "y": float(i % 3)} for i in range(20)]
    f = one("style", {"facts": {}, "texts": rows}, "map")
    used = {c.get("class") for c in etree.fromstring(f.svg.encode()).iter(f"{S}circle")}
    assert used <= {"s1", "s2", "s3", "s0"} and "სხვა" in text(f)


def test_network_ties_show_chance_and_the_note_warns():
    r = {"facts": {}, "pairs": [{"unit": "p", "pair": ["ა", "ბ"], "together": 4, "expected": 1.0, "p": 0.01}, {"unit": "p", "pair": ["ა", "გ"], "together": 1, "expected": 1.0, "p": 0.6}], "characters": [{"unit": "p", "character": c, "mentions": 3} for c in "აბგ"], "over_time": []}
    f = one("network", r, "network")
    lines = etree.fromstring(f.svg.encode()).findall(f".//{S}line")
    assert {x.get("class") for x in lines} == {"s1", "rule2"} and "არ ნიშნავს" in f.note


def test_places_with_coordinates_make_a_map_and_geojson():
    e = [{"entry": "მცხეთა", "kind": "place", "count": 5, "per_10k": 1.0, "at": [44.72, 41.84], "uncertainty": "ქალაქის ცენტრი"}, {"entry": "სიკვდილი", "kind": "theme", "count": 1, "per_10k": 1.0}]
    f = one("themes", {"facts": {}, "entries": e}, "places")
    assert len(marks(f)) == 1
    g = charts.geojson({"entries": e})
    assert g["features"][0]["geometry"] == {"type": "Point", "coordinates": [44.72, 41.84]} and len(g["features"]) == 1 and g["features"][0]["properties"]["uncertainty"]


def test_empty_tables_give_no_picture():
    assert charts.figures("words", {"facts": {}, "words": []}) == [] and charts.figures("collation", {"facts": {}, "entries": [], "classes": [], "witnesses": []}) == []


def test_colour_of_a_key_word_follows_the_corrected_test_and_not_its_interval():
    # Validation of Phase 13: among the highest ranked words 15 to 30 percent of the intervals miss zero although the groups were drawn by lot.
    row = {"zeta": 0.5, "target_per_10k": 9.0, "comparison_per_10k": 2.0, "difference": 7.0, "low": 1.0, "high": 12.0, "target_texts": 6, "comparison_texts": 6, "p": 0.01, "log_likelihood": 9.0}
    fig = one("keywords", {"keywords": [row | {"word": "ხმა", "p_adjusted": 0.02}, row | {"word": "ქარი", "p_adjusted": 0.4}], "facts": {"target": "ა"}}, "keywords")
    svg = etree.fromstring(fig.svg.encode())
    assert [e.get("fill") for e in svg.iter(f"{S}circle")] == [charts.FILL["s1"], charts.FILL["s0"]]
