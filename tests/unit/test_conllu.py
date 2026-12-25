import pytest

from gtrdh.linguistic.conllu import as_text, parse, serialize
from gtrdh.preprocessing.evaluate import borders

SAMPLE = """# newdoc id = one
# sent_id = a1
# text = ამისთჳსცა მოვიდა, კაცი.
1-2\tამისთჳსცა\t_\t_\t_\t_\t_\t_\t_\t_
1\tამის\tესე\tPRON\t_\tCase=Gen|Number=Sing\t3\tobl\t_\t_
2\tთჳსცა\tთჳს\tADP\t_\t_\t1\tcase\t_\t_
3\tმოვიდა\tმოსვლა\tVERB\t_\t_\t0\troot\t_\tSpaceAfter=No
4\t,\t,\tPUNCT\t_\t_\t3\tpunct\t_\t_
5\tკაცი\tკაცი\tNOUN\t_\t_\t3\tnsubj\t_\tSpaceAfter=No
6\t.\t.\tPUNCT\t_\t_\t3\tpunct\t_\t_

# sent_id = a2
# annotation_status = automatic-draft
# text = სახლში.
1\tსახლ\tსახლი\tNOUN\t_\tCase=Dat\t0\troot\t_\tSpaceAfter=No
2\tში\tში\tADP\t_\t_\t1\tcase\t_\tSpaceAfter=No
3\t.\t.\tPUNCT\t_\t_\t1\tpunct\t_\t_
"""


def test_written_words_and_their_parts():
    a, b = parse(SAMPLE)
    assert [t.form for t in a.tokens] == ["ამისთჳსცა", "მოვიდა", ",", "კაცი", "."]
    assert [(w.form, w.lemma, w.upos, w.feats) for w in a.tokens[0].words] == [("ამის", "ესე", "PRON", {"Case": "Gen", "Number": "Sing"}), ("თჳსცა", "თჳს", "ADP", {})]
    assert a.tokens[1].words[0].head == 0 and a.tokens[0].words[0].deprel == "obl"
    assert not a.draft and b.draft and b.meta["sent_id"] == "a2"


def test_text_and_offsets():
    text, places = as_text(parse(SAMPLE))
    assert text == "ამისთჳსცა მოვიდა, კაცი. სახლში."
    assert all(text[s:e] == t.form for sent in places for t, s, e in sent.tokens)
    assert [text[p.start:p.end] for p in places] == ["ამისთჳსცა მოვიდა, კაცი.", "სახლში."]


def test_split_words_can_be_joined_for_treebanks_that_cut_endings():
    b = parse(SAMPLE, join_split_words=True)[1]
    assert [t.form for t in b.tokens] == ["სახლში", "."] and [w.form for w in b.tokens[0].words] == ["სახლ", "ში"]


def test_a_text_line_that_disagrees_with_the_words_is_refused():
    with pytest.raises(ValueError, match="a1"):
        as_text(parse(SAMPLE.replace("# text = ამისთჳსცა მოვიდა", "# text = სხვა მოვიდა")))


def test_broken_lines_are_refused_with_their_number():
    with pytest.raises(ValueError, match="line 2"):
        parse("# sent_id = x\n1\tა\tბ\n\n")


def test_serialized_words_can_be_read_again():
    s = parse(SAMPLE)
    again = parse(serialize([[t.form for t in x.tokens] for x in s]))
    assert [[t.form for t in x.tokens] for x in again] == [[t.form for t in x.tokens] for x in s]


def test_scores_for_borders():
    assert borders([(0, 2), (3, 5)], [(0, 2), (3, 4)]) == {"precision": 0.5, "recall": 0.5, "f1": 0.5, "gold": 2, "found": 2, "right": 1}
    assert borders([], [])["f1"] is None


def test_a_feature_without_a_value_is_refused_with_its_line():
    # Seen in the development files of UD_Georgian-GEOWIKI, where some columns are shifted.
    with pytest.raises(ValueError, match="line 2.*VERB"):
        parse("# sent_id = x\n1\tა\tა\tNOUN\t_\tVERB\t0\troot\t_\t_\n\n")
