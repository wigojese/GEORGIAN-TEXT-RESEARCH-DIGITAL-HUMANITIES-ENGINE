import pytest

from gtrdh.characters import network as nw


def test_pairs_are_compared_with_chance():
    units = [{"ა", "ბ"} if i in {k * k for k in range(1, 11)} else {"გ"} for i in range(110)]
    e = {tuple(x["pair"]): x for x in nw.pairs(units)}
    x = e["ა", "ბ"]
    assert x["together"] == 10 and x["expected"] == pytest.approx(100 / 110) and x["p"] == pytest.approx(1 / 110) and ("ა", "გ") not in e


def test_one_long_scene_is_one_observation():
    assert nw.pairs([{"ა", "ბ"}] * 10 + [{"გ"}] * 10)[0]["p"] == 1 / 20           # unit by unit it would look like ten


def test_people_who_are_everywhere_meet_often_by_chance():
    units = [{"ა", "ბ"}] * 9 + [{"ა"}, {"ბ"}]
    assert nw.pairs(units)[0]["p"] > 0.5


def test_measures_of_a_star():
    units = [{"ც", x} for x in "აბგდ"] * 3
    r = {x["character"]: x for x in nw.measures(units, resamples=50, seed=1)["characters"]}
    assert r["ც"]["degree"] == 4 and r["ც"]["betweenness"] == 1.0 and r["ა"]["betweenness"] == 0 and r["ც"]["strength"] == 12
    assert r["ც"]["first_in_resamples"] == 1.0


def test_groups_are_shown_next_to_a_random_network():
    units = ([{"ა", "ბ"}, {"ბ", "გ"}, {"ა", "გ"}] + [{"დ", "ე"}, {"ე", "ვ"}, {"დ", "ვ"}]) * 3 + [{"ა", "დ"}]
    g = nw.groups(units, seed=1, random_networks=50)
    assert sorted(map(sorted, g["groups"])) == [["ა", "ბ", "გ"], ["დ", "ე", "ვ"]] and g["modularity"] > g["random_mean"]


def test_nobody_together_is_an_answer():
    assert nw.pairs([{"ა"}, {"ბ"}]) == [] and nw.measures([{"ა"}, {"ბ"}], resamples=5, seed=1)["characters"][0]["degree"] == 0


def test_circles_around_one_main_person_are_compared_fairly():
    """A hero travels: home, one circle, another circle. The hero's many ties must not hide the circles."""
    circle = lambda *who: [{"გმირი", a, b} for a in who for b in who if a < b] + [{"გმირი", a} for a in who]
    units = circle("ა", "ბ", "გ") * 3 + circle("დ", "ე", "ვ") * 3 + [{"გმირი"}] * 20
    g = nw.groups(units, seed=1, random_networks=99)
    assert g["modularity"] > g["random_mean"] and g["random_at_least"] < 0.5 and any({"დ", "ე", "ვ"} <= set(x) for x in g["groups"])
