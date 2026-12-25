"""Chapter headings in the text and proposed borders. All examples were written for the tests."""
import random

from gtrdh.narrative import divisions as dv


def test_headings_that_stand_in_the_text():
    t = "I\n\nკაცი მოვიდა.\n\nII.\n\nქალი წავიდა.\n\nთავი მესამე\n\nდაღამდა.\n\n4. კარი მეოთხე\n\nგათენდა."
    h = dv.headings(t)
    assert [t[s:e] for s, e in h] == ["I", "II.", "თავი მესამე", "4. კარი მეოთხე"]


def test_a_short_sentence_is_not_a_heading():
    assert dv.headings("თავი ასტკივდა.\n\nთავი ჩაღუნა და წავიდა სახლში.\n\nის I კლასში იყო.") == []


def test_chapters_cover_the_text_without_gaps():
    t = "შესავალი " + "სიტყვა " * 40 + "\n\nI\n\nერთი.\n\nII\n\nორი."
    c = dv.chapters(t)
    assert [t[s:e].split()[0] for s, e in c] == ["შესავალი", "I", "II"] and c[0][0] == 0 and c[-1][1] == len(t) and all(a[1] == b[0] for a, b in zip(c, c[1:]))


def test_the_title_of_a_text_is_not_a_chapter():
    t = "# სათაური\n\nI\n\nერთი.\n\nII\n\nორი."
    assert [t[s:e].split()[0] for s, e in dv.chapters(t)] == ["#", "II"]


def story(seed=1):
    """Four parts with words of their own; each new part begins with an expression of time and a long paragraph."""
    r, out, starts, at = random.Random(seed), [], [], 0
    for k in range(4):
        words = ["".join(r.choice("აბგდევზთიკლმნოპრსტუფქღყშჩც") for _ in range(7)) for _ in range(25)]
        for i in range(8):
            n = 60 if i == 0 else 25
            p = ("მეორე დღეს " if i == 0 else "") + " ".join(r.choice(words) for _ in range(n)) + "."
            if i == 0 and k:
                starts.append(at)
            out.append(p)
            at += len(p) + 2
    return "\n\n".join(out), starts


def test_borders_are_proposed_where_the_vocabulary_and_the_time_change():
    text, starts = story()
    got = dv.propose(text, count=3)
    assert [b["start"] for b in got["borders"]] == starts
    b = got["borders"][0]
    assert "time expression" in b["reasons"] and "new vocabulary" in b["reasons"] and b["score"] > 0
    assert set(b["signals"]) == set(dv.WEIGHTS)


def test_the_number_of_borders_follows_from_the_scores_when_nobody_names_it():
    text, starts = story()
    got = [b["start"] for b in dv.propose(text)["borders"]]
    assert set(starts) <= set(got) and len(got) <= 6


def test_a_text_without_paragraphs_gives_no_borders_and_says_so():
    r = dv.propose("ერთი გრძელი აბზაცი " * 50)
    assert r["borders"] == [] and "paragraph" in r["note"]


def test_the_measures_of_agreement():
    words = [0, 10, 20, 30, 40, 50]                                    # words before each gap 0..5
    assert dv.agreement([2, 4], [2, 4], words, tolerance=0) == {"found": 1.0, "right": 1.0, "window_diff": 0.0}
    r = dv.agreement([1, 4], [2, 4], words, tolerance=0)
    assert r["found"] == r["right"] == 0.5 and r["window_diff"] > 0
    assert dv.agreement([1, 4], [2, 4], words, tolerance=10)["found"] == 1.0
