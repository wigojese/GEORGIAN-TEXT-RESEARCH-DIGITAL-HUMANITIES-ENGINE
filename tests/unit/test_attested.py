import json

import pytest

from gtrdh.linguistic.attested import Attested, evaluate
from gtrdh.linguistic.conllu import parse


def tb(*rows, status=""):
    out = []
    for i, r in enumerate(rows):
        out.append(f"# sent_id = s{i}\n{status}" + "".join(f"{n}\t{f}\t{l}\t{u}\t_\t{x}\t_\t_\t_\t_\n" for n, (f, l, u, x) in enumerate(r, 1)))
    return parse("\n".join(out) + "\n")


CAC = ("კაცისა", "კაცი", "NOUN", "Case=Gen")
TRAIN = tb([CAC, ("მამისა", "მამაჲ", "NOUN", "Case=Gen"), ("მოვიდა", "მოსვლა", "VERB", "_")], [CAC, ("არს", "ყოფა", "AUX", "_")], [("კაცისა", "კაცი", "ADJ", "_"), ("სახლისა", "სახლი", "NOUN", "Case=Gen")])


def test_attested_forms_keep_all_their_readings_in_order_of_frequency():
    a = Attested.learn(TRAIN, name="t")
    r = a.lookup("კაცისა")
    assert [(x.lemma, x.upos, x.feats, x.basis, round(x.score, 2)) for x in r] == [("კაცი", "NOUN", {"Case": "Gen"}, "attested", 0.67), ("კაცი", "ADJ", {}, "attested", 0.33)]


def test_unknown_forms_are_guessed_by_their_ending_and_say_so():
    g = Attested.learn(TRAIN, name="t").lookup("ღმრთისა")
    assert g[0].lemma == "ღმრთი" and g[0].basis == "guessed" and 0 < g[0].score <= 1


def test_guessing_can_be_switched_off_and_nothing_is_said_then():
    assert Attested.learn(TRAIN, name="t").lookup("ღმრთისა", guess=False) == []


def test_a_form_without_a_known_ending_gets_no_reading():
    assert Attested.learn(TRAIN, name="t").lookup("ქჰქ") == []


def test_words_marked_as_draft_are_left_out():
    draft = tb([("ჩუენ", "ჩუენ", "PRON", "_")], status="# annotation_status = automatic-draft\n")
    assert Attested.learn(TRAIN + draft, name="t").lookup("ჩუენ", guess=False) == []


def test_the_same_data_give_the_same_model():
    assert json.dumps(Attested.learn(TRAIN, name="t").fingerprint()) == json.dumps(Attested.learn(TRAIN, name="t").fingerprint())


def test_a_written_word_with_two_parts_is_kept_together():
    s = parse("1-2\tამისთჳსცა\t_\t_\t_\t_\t_\t_\t_\t_\n1\tამის\tესე\tPRON\t_\t_\t_\t_\t_\t_\n2\tთჳსცა\tთჳს\tADP\t_\t_\t_\t_\t_\t_\n\n")
    a = Attested.learn(s, name="t")
    assert [[(p.form, p.lemma) for p in r.parts] for r in a.written("ამისთჳსცა")] == [[("ამის", "ესე"), ("თჳსცა", "თჳს")]]
    assert a.written("კაცისა") == []


def test_evaluation_counts_attested_guessed_and_missing_words_apart():
    e = evaluate(Attested.learn(TRAIN, name="t"), tb([CAC, ("ღმრთისა", "ღმერთი", "NOUN", "Case=Gen"), ("ქჰქ", "ქჰქ", "X", "_")]))
    assert e["words"] == 3 and e["attested"]["words"] == 1 and e["guessed"]["words"] == 1 and e["no_reading"] == 1
    assert e["lemma"] == pytest.approx(1 / 3) and e["upos"] == pytest.approx(2 / 3)
