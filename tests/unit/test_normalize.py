import unicodedata

import pytest

from gtrdh.preprocessing import profiles
from gtrdh.preprocessing.normalize import PositionMap, apply, changes, unicode_forms


def check_alignment(source, result):
    """Alignment rows cover both texts without gaps, and copied parts are equal."""
    a = b = 0
    for r in result.alignment:
        assert (r.start, r.parent_start) == (a, b)
        if r.rule == "copy":
            assert result.text[r.start:r.end] == source[r.parent_start:r.parent_end]
        a, b = r.end, r.parent_end
    assert (a, b) == (len(result.text), len(source))


@pytest.mark.parametrize("name", sorted(profiles.BUILT_IN))
@pytest.mark.parametrize("text", ["", "ა", "ႱႨႲႷႭჃႠჲ  ⴋⴈⴑⴈ\r\n\n\n\nთჳს\u00adსა „ა“ – ა\u0301 e\u0301", "\u200b\u200b", "  ა  \n  ბ  "])
def test_every_profile_keeps_a_complete_alignment(name, text):
    check_alignment(text, apply(text, profiles.BUILT_IN[name]))


def test_clean_changes_only_what_cannot_be_seen():
    r = apply("ერ\u00adთი  \t სიტ\u200bყვა e\u0301\n\n\n\nბოლო¬\nსა", profiles.BUILT_IN["clean"])
    assert r.text == "ერთი სიტყვა é\n\nბოლოსა"
    assert {a.rule for a in r.alignment} == {"copy", "invisible", "whitespace", "nfc", "line-hyphen"}


def test_ordinary_hyphen_at_a_line_end_is_kept_and_reported():
    r = apply("სიტ-\nყვა", profiles.BUILT_IN["clean"])
    assert r.text == "სიტ-\nყვა"
    assert [p.code for p in r.problems] == ["line-end-hyphen"]


def test_single_line_breaks_stay_because_verse_needs_them():
    assert apply("ა \n ბ", profiles.BUILT_IN["clean"]).text == "ა\nბ"


def test_all_georgian_scripts_become_the_same_mkhedruli_letters_by_unicode_name():
    p = profiles.BUILT_IN["historical-letters"]
    n = 0
    for lo, hi in ((0x10A0, 0x10CD), (0x2D00, 0x2D2D), (0x1C90, 0x1CBF)):
        for o in range(lo, hi + 1):
            name = unicodedata.name(chr(o), "")
            if name:
                assert unicodedata.name(apply(chr(o), p).text) == "GEORGIAN LETTER " + name.split(" LETTER ")[1]
                n += 1
    assert n == 40 + 40 + 46


def test_historical_letters_are_not_modernised():
    assert apply("ႫႤႴჁ ჩუენ თჳს ႰႠჲ", profiles.BUILT_IN["historical-letters"]).text == "მეფჱ ჩუენ თჳს რაჲ"


def test_search_profile_brings_spelling_variants_together():
    p = profiles.BUILT_IN["old-search"]
    assert apply("სიტყჳსა", p).text == apply("სიტყუისა", p).text == apply("სიტყვისა", p).text == "სიტყვისა"
    assert apply("ჩუენ", p).text == "ჩვენ" and apply("მეფჱ", p).text == "მეფე" and apply("ႱႭჃႪႨ", p).text == "სული"
    assert p.layer == "analytical"


def test_several_rules_on_one_place_keep_all_names_and_the_whole_source_span():
    r = apply("ႭჃ", profiles.BUILT_IN["old-search"])
    assert r.text == "უ" and [(a.parent_start, a.parent_end, a.rule) for a in r.alignment] == [(0, 2, "mkhedruli+digraph-u")]


def test_positions_lead_back_to_the_source():
    src = "ა\u00adბ  გ"
    r = apply(src, profiles.BUILT_IN["clean"])
    assert r.text == "აბ გ"
    m = PositionMap(r.alignment)
    assert m.to_parent(1, 2) == (2, 3)
    assert m.to_parent(0, 2) == (0, 3)
    assert src[slice(*m.to_parent(3, 4))] == "გ"
    assert m.from_parent(0, 3) == (0, 2)
    assert m.from_parent(5, 6) == (3, 4)


def test_changes_are_counted_by_rule_with_examples():
    c = changes("ა\u00adბ\u00adგ", apply("ა\u00adბ\u00adგ", profiles.BUILT_IN["clean"]))
    assert c == [{"rule": "invisible", "count": 2, "examples": [{"at": 1, "from": "\u00ad", "to": ""}, {"at": 3, "from": "\u00ad", "to": ""}]}]


def test_custom_profile_from_yaml_and_refusals():
    p = profiles.from_dict({"name": "mine", "version": "1", "purpose": "test", "stages": ["old"], "layer": "analytical", "rules": ["nfc", {"id": "x-to-kh", "find": "ჴ", "replace": "ხ"}]})
    assert apply("ჴმაჲ", p).text == "ხმაჲ"
    for bad in ({"rules": ["no-such-rule"]}, {"layer": "diplomatic"}, {"name": "clean"}, {"rules": [{"id": "e", "find": "", "replace": "x"}]}):
        with pytest.raises(ValueError):
            profiles.from_dict({"name": "m", "version": "1", "purpose": "t", "stages": ["old"], "layer": "analytical", "rules": ["nfc"], **bad})


def test_unicode_forms_reports_nfc_and_nfd_without_changing_anything():
    assert unicode_forms("é") == {"characters": 1, "is_nfc": True, "is_nfd": False, "nfc_characters": 1, "nfd_characters": 2, "combining_marks": 0}


def test_random_texts_with_random_rules_never_lose_a_position():
    import random
    rng = random.Random(7)
    pool = ["ა", "ჳ", "ო", "უ", "ჲ", "Ⴃ", "ⴍ", " ", "\n", "\u00ad", "\u0301", "e", "«", "...", "¬\n", "ჱ"]
    for _ in range(300):
        src = "".join(rng.choices(pool, k=rng.randrange(0, 25)))
        for p in profiles.BUILT_IN.values():
            r = apply(src, p)
            check_alignment(src, r)
            m = PositionMap(r.alignment)
            for i in range(len(r.text)):
                s, e = m.to_parent(i, i + 1)
                assert 0 <= s < e <= len(src)
                a, b = m.from_parent(s, e)
                assert a <= i < b


def test_a_long_text_is_fast():
    import time
    src = "თჳს\u00ad სიტყჳსა  და\n" * 40_000
    t = time.perf_counter()
    r = apply(src, profiles.BUILT_IN["old-search"])
    m = PositionMap(r.alignment)
    for i in range(0, len(r.text), 50):
        m.to_parent(i, i + 5)
    assert time.perf_counter() - t < 20
