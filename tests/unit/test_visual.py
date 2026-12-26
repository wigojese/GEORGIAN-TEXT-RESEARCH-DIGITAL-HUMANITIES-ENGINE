"""Forms, sheets and the pages of the visual engine, without a database."""
import re

import pytest
from pydantic import ValidationError

from gtrdh import labels, study
from gtrdh.runs import Refused
from gtrdh.visual import compose, publish, registry, spec

VIEW = {"title": "ვინ როდის", "form": "falls", "runs": [1]}
STORY = {"title": "ამბავი", "question": "რა ჩანს?", "introduction": "შესავალი", "limitations": ["ერთი ტექსტი"], "sections": [{"kind": "explore", "title": "ხედი", "view": VIEW}]}


def test_every_family_has_two_forms_and_every_form_says_what_it_hides():
    for code, f in registry.FAMILIES.items():
        assert set(f["methods"]) <= set(study.ANALYSES) and len(registry.of_family(code)) >= 2
    for f in registry.FORMS.values():
        assert f.family in registry.FAMILIES and all((f.shows, f.hides, f.encodings, f.needs, f.actions, f.phone, f.scale))
        assert {c.role for c in f.controls} <= {"look", "filter"} and len({c.name for c in f.controls}) == len(f.controls)


def test_every_form_of_the_catalogue_is_drawn_by_the_page():
    drawn = "".join(p.read_text(encoding="utf-8") for p in publish.STATIC.glob("form-*.js"))
    for f in registry.FORMS.values():
        assert re.search(rf"export const {f.code} = ", drawn), f.code


@pytest.mark.parametrize("change", [{"form": "pie"}, {"state": {"nonsense": 1}}, {"runs": []}, {"colours": ["#ffee99"]}, {"colours": ["red"]}, {"extra": 1},
                                    {"groups": [{"name": "ა", "members": ["x"]}, {"name": "ბ", "members": ["x"]}]}, {"groups": [{"name": "ა", "members": ["x"], "colour": "#f3f3f3"}]}])
def test_a_view_that_cannot_be_drawn_or_seen_is_refused(change):
    with pytest.raises(ValidationError):
        spec.View.model_validate(VIEW | change)


def test_outlined_marks_may_be_pale():
    assert spec.View(title="რკალი", form="dial", runs=[1], colours=["#f3b63c"]).colours


@pytest.mark.parametrize("colour", ["#f4f1ea", "#fff8e7", "#222222", "#b0c4de"])
def test_the_ground_of_a_story_is_light_and_never_beige(colour):
    with pytest.raises(ValidationError):
        spec.Story.model_validate(STORY | {"colour": colour})


@pytest.mark.parametrize("colour", ["#ffffff", "#eef1fb", "#e2f4ec"])
def test_light_cool_grounds_are_allowed(colour):
    assert spec.Story.model_validate(STORY | {"colour": colour}).colour == colour


@pytest.mark.parametrize("section", [{"kind": "steps", "title": "ა", "view": VIEW}, {"kind": "text", "title": "ა"}, {"kind": "text", "title": "ა", "text": "ბ", "view": VIEW}, {"kind": "explore", "title": "ა"},
                                     {"kind": "across", "title": "ა", "view": VIEW, "steps": [{"text": "1"}, {"text": "2"}]}, {"kind": "slides", "title": "ა", "view": VIEW}])
def test_a_section_must_have_what_its_scrolling_needs(section):
    with pytest.raises(ValidationError):
        spec.Story.model_validate(STORY | {"sections": [section]})


def test_a_story_without_limits_is_refused():
    with pytest.raises(ValidationError):
        spec.Story.model_validate(STORY | {"limitations": []})


def test_choices_are_held_against_the_data():
    d, form = {"names": ["ა", "ბ"], "units": [[0, 5, "I"]]}, registry.FORMS["falls"]
    spec.check_state(form, {"who": 1, "unit": 0}, d)
    for wrong in ({"who": 2}, {"who": [1]}, {"unit": True}, {"who": "ა"}):
        with pytest.raises(Refused):
            spec.check_state(form, wrong, d)
    with pytest.raises(Refused):
        spec.check_state(registry.FORMS["matrix"], {"least": 0}, d)
    spec.check_state(registry.FORMS["lines"], {"kinds": ["paraphrase"]}, {"texts": []})
    with pytest.raises(Refused):
        spec.check_state(registry.FORMS["lines"], {"kinds": ["theft"]}, {"texts": []})


def test_contrast_follows_wcag():
    assert round(spec.contrast("#000000"), 1) == 21 and round(spec.contrast("#767676"), 2) == 4.54


def test_the_foundation_keeps_its_own_rules():
    css = "\n".join(f.read_text(encoding="utf-8") for f in [publish.STATIC / "visual.css", publish.STATIC.parents[1] / "app/static/app.css"])
    assert "prefers-color-scheme" not in css and "border-radius:9" not in css and "backdrop-filter" not in css
    assert "prefers-reduced-motion" in css and ":focus-visible" in css
    spaces, marks = set(re.findall(r"(--g\d):", css)), set(re.findall(r"(--s\d):", css))
    assert spaces and marks and set(re.findall(r"var\((--[a-z]+\d?)", css)) <= set(re.findall(r"(--[a-z]+\d?):", css)) | {"--c", "--p", "--f"}
    scripts = [f for f in publish.STATIC.glob("*.js") if f.name != "d3.min.js"]
    for f in scripts:
        text = f.read_text(encoding="utf-8")
        assert "innerHTML" not in text and "https://" not in text, f.name
        assert not re.search(r"addEventListener\('(wheel|mousewheel)'", text), f.name       # the wheel belongs to the reader


def test_letters_come_with_their_licences():
    for font, licence in (("google-sans.woff2", "OFL-google-sans.txt"), ("noto-serif-georgian.woff2", "OFL-noto-serif-georgian.txt"), ("noto-sans-georgian.woff2", "OFL-noto-sans-georgian.txt")):
        assert (publish.STATIC / font).read_bytes()[:4] == b"wOF2" and "SIL OPEN FONT LICENSE" in (publish.STATIC / licence).read_text(encoding="utf-8").upper()
    assert "Permission to use" in (publish.STATIC / "LICENSE-d3.txt").read_text(encoding="utf-8")


def test_refusals_of_the_views_are_in_georgian():
    for text in ("The form 'falls' cannot show run 3 of 'words'", "Name each run once", "The data have no who 7", "Version 1 was already changed: the newer one is 2", "There is no saved view 9", "The ground of a story is not beige or cream", "These runs counted different texts. Compare only runs over the same corpus"):
        assert not re.search(r"[a-z]{5}", labels.refusal(text)), text


@pytest.mark.parametrize("change", [{"sections": [{"kind": "text", "title": "ა", "text": "ბ", "hidden": True}]}, {"opening": {"kind": "picture"}}, {"opening": {"kind": "poster", "view": VIEW}},
                                    {"sections": [{"kind": "pair", "title": "ა", "view": VIEW, "steps": [{"text": "ერთი"}]}]}])
def test_an_opening_a_pair_and_hidden_parts_must_make_sense(change):
    with pytest.raises(ValidationError):
        spec.Story.model_validate(STORY | change)


def test_a_number_counts_as_said_when_it_was_only_rounded():
    says = ["სულ 1 662 სტროფი, 0,664"]
    assert compose.unsupported("1662 სტროფი, 0,66", says) == [] and compose.unsupported("190 სტროფი", says) == ["190"]
