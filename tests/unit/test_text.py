import unicodedata

from gtrdh import text
from gtrdh.legacy import decode, legacy_score, status_of_font


def codes(problems):
    return {p.code for p in problems}


def test_script_profile_keeps_the_four_georgian_scripts_apart():
    p = text.script_profile("ႠⴀაᲐ a я 1")
    assert (p["asomtavruli"], p["nuskhuri"], p["mkhedruli"], p["mtavruli"]) == (1, 1, 1, 1)
    assert p["latin"] == 1 and p["cyrillic"] == 1


def test_old_letters_are_mkhedruli():
    assert text.script_profile("ჱჲჳჴჵჶჷჸ")["mkhedruli"] == 8


def test_clean_georgian_has_no_problems():
    assert text.check("მოგზაურობა დაიწყო. ესე ამბავი.") == []


def test_replacement_and_private_use_characters_are_located():
    ps = {p.code: p for p in text.check("აბ\ufffdგ\uf0c8")}
    assert (ps["replacement-character"].start, ps["replacement-character"].end) == (2, 3)
    assert ps["private-use-character"].start == 4


def test_latin_letter_inside_georgian_word_is_reported():
    p = next(p for p in text.check("სახ" + "o" + "ლი დგას") if p.code == "mixed-script-word")
    assert (p.start, p.end) == (0, 6)


def test_mixed_georgian_scripts_in_one_word_are_not_an_error():
    assert "mixed-script-word" not in codes(text.check("Ⴑახელი"))


def test_non_nfc_text_is_reported_not_changed():
    s = unicodedata.normalize("NFD", "é")
    assert "not-nfc" in codes(text.check(s))


def test_legacy_decoding_is_one_to_one_and_keeps_length():
    raw = "leqsi da proza, Sesavali; uTavsaTuro `Wabuki~"
    out = decode(raw)
    assert out.text == "ლექსი და პროზა, შესავალი; უთავსათურო „ჭაბუკი“"
    assert len(out.text) == len(raw)


def test_every_modern_letter_has_a_key():
    keys = "abgdevzTiklmnopJrstufqRySCcZwWxjh"
    assert decode(keys).text == "აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ"


def test_archaic_y_letter():
    assert decode("usxeuloÁTa").text == "უსხეულოჲთა"


def test_unmapped_capital_is_reported_not_guessed():
    out = decode("Aba")
    assert out.text[0] == "A" and out.unmapped == {0}


def test_unicode_georgian_in_a_legacy_font_run_is_left_alone():
    assert decode("აბგ").text == "აბგ"


def test_font_status():
    assert status_of_font("AcadNusx") == "verified"
    assert status_of_font("AcadNusx;Times New Roman") == "verified"
    assert status_of_font("LitNusx") == "suspected"
    assert status_of_font("Sylfaen") is None and status_of_font(None) is None


def test_legacy_score_separates_encoded_georgian_from_english():
    geo = "es aris Zveli teqsti, romelic SemorCa da romlis avtoric ar aris cnobili, magram Cven viciT misi saxeli"
    eng = "This is an old text whose author is not known, but da Vinci and other names occur in it as well"
    assert legacy_score(geo) > 0.5 > legacy_score(eng)
    assert "legacy-georgian-suspected" in codes(text.check(geo * 3))
    assert "legacy-georgian-suspected" not in codes(text.check(eng * 3))


def test_a_passage_that_stands_twice_is_reported():
    import random

    from tests.unit.test_reuse import invented
    words = invented(random.Random(8), 1000)()
    once, twice = " ".join(words), " ".join(words + words[200:400])
    assert not [p for p in text.check(once) if p.code == "repeated-passage"]
    p, = [p for p in text.check(twice) if p.code == "repeated-passage"]
    assert p.count == 200 and twice[p.start:p.end].split() == words[200:400]
