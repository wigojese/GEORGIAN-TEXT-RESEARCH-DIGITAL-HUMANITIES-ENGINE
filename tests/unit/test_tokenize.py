import pytest

from gtrdh.preprocessing.tokenize import RULES, sentences, tokenize


def forms(text, period="modern"):
    return [t.form for t in tokenize(text, period)]


def sents(text, period="modern", **kw):
    return [text[s:e] for s, e in sentences(text, tokenize(text, period), period, **kw)]


def test_tokens_are_exact_substrings_in_order():
    text = "„რაჲ-იგი“, ქ(რისტ)ე: 30-იან 12,5% ႣႠ ⴃⴀ!"
    last = 0
    for t in tokenize(text, "old"):
        assert text[t.start:t.end] == t.form and t.start >= last
        last = t.end


@pytest.mark.parametrize("text,expected", [
    ("რომელი-იგი მოვიდა.", ["რომელი-იგი", "მოვიდა", "."]),
    ("1960-იან წლებში", ["1960-იან", "წლებში"]),
    ("მე-16 საუკუნე", ["მე-16", "საუკუნე"]),
    ("12,5 და 1905-1978.", ["12,5", "და", "1905-1978", "."]),
    ("H2O, 5α-DHP და სიტყვა12", ["H2O", ",", "5α-DHP", "და", "სიტყვა", "12"]),
    ("30% და 98%-ს", ["30", "%", "და", "98%-ს"]),
    ("ქ(რისტ)ე", ["ქ(რისტ)ე"]),
    ("შ[ეიწყალ]ე", ["შ[ეიწყალ]ე"]),
    ("სახლი (დიდი)", ["სახლი", "(", "დიდი", ")"]),
    ("სახლი—ეზო", ["სახლი", "—", "ეზო"]),
    ("ა\u0304ბ", ["ა\u0304ბ"]),
    ("რა...", ["რა", "..."]),
])
def test_word_borders(text, expected):
    assert forms(text, "old") == expected


def test_abbreviations_belong_to_modern_rules_only():
    assert forms("ე.წ. ძვ. ბერძნ. სიტყვა ი. გოგებაშვილი") == ["ე.წ.", "ძვ.", "ბერძნ.", "სიტყვა", "ი.", "გოგებაშვილი"]
    assert forms("ძვ. სიტყვა", "old") == ["ძვ", ".", "სიტყვა"]


def test_kinds():
    assert [t.kind for t in tokenize("ა 5 . ₾", "modern")] == ["word", "number", "punctuation", "symbol"]


def test_sentences_do_not_break_after_abbreviations_and_initials():
    assert sents("ეს ე.წ. სიტყვაა. ი. გოგებაშვილი მოვიდა! მართლა? კი.") == ["ეს ე.წ. სიტყვაა.", "ი. გოგებაშვილი მოვიდა!", "მართლა?", "კი."]


def test_closing_quotes_stay_with_their_sentence():
    assert sents("„მოდი!“ თქვა. ბოლო") == ["„მოდი!“", "თქვა.", "ბოლო"]


def test_paragraph_separator_and_colon():
    assert sents("პირველი ჻ მეორე", "old") == ["პირველი ჻", "მეორე"]
    assert sents("რქუა მას: მოვედ.", "old") == ["რქუა მას: მოვედ."]
    assert sents("რქუა მას: მოვედ.", "old", colon_ends=True) == ["რქუა მას:", "მოვედ."]


def test_a_blank_line_or_a_given_break_ends_a_sentence_but_a_verse_line_does_not():
    assert sents("სათაური\n\nტექსტი\nგრძელდება") == ["სათაური", "ტექსტი\nგრძელდება"]
    text = "სათაური\nტექსტი"
    assert [text[s:e] for s, e in sentences(text, tokenize(text, "modern"), "modern", breaks=[8])] == ["სათაური", "ტექსტი"]


def test_every_period_has_rules():
    assert set(RULES) == {"old", "middle", "new", "modern"}
    with pytest.raises(ValueError):
        tokenize("ა", "ancient")


def test_empty_text():
    assert tokenize("", "old") == [] and sentences("", [], "old") == []
