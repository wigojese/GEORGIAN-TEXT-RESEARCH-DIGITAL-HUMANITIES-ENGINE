from gtrdh.analysis import verse

HIGH = ["მეფე საწოლს შემოვიდა სევდიანი, დაღრეჯილი;", "მისგან კიდე არვინ შეჰყვა, ავთანდილ უჩს ვითა შვილი.", "ყველაკაი გაიყარა, ჯალაბი ჩანს არ-დაჯრილი.", "გაბედითდა სიხარული, ჩაღანა და ჩანგი ტკბილი."]
LOW = ["რომელმან შექმნა სამყარო ძალითა მით ძლიერითა,", "ზეგარდმოთ არსნი სულითა ყვნა ზეცით მონაბერითა,", "ჩვენ, კაცთა, მოგვცა ქვეყანა, გვაქვს უთვალავი ფერითა,", "მისგან არს ყოვლი ხელმწიფე სახითა მის მიერითა"]


def test_syllables_are_vowels_and_old_vowel_letters_count():
    assert verse.syllables("მონაბერითა") == 5
    assert verse.syllables("ჱ") == 1 and verse.syllables("ჵ") == 1 and verse.syllables("მით") == 1 and verse.syllables("ყვნა") == 1


def test_the_two_kinds_of_shairi_are_told_by_word_borders():
    assert verse.halves(HIGH[0]) == (16, ("even", "even"))
    assert verse.halves(LOW[0]) == (16, ("uneven", "either"))       # "ძალითა მით" ends after three and after four
    assert verse.kind(HIGH) == "high" and verse.kind(LOW) == "low"


def test_a_compound_with_a_hyphen_is_one_word():
    assert verse.halves("ვის ჰშვენის, - ლომსა, - ხმარება შუბისა, ფარ-შიმშერისა,") == (16, ("uneven", "uneven"))


def test_a_half_that_allows_both_readings_decides_nothing():
    n, h = verse.halves("რასა ვინ ეძებთ, რას აქმნევთ? ბედია მაყივნებელი")
    assert n == 16 and h[1] == "uneven"
    assert verse.halves("მე და შენ აქ დავრჩებოდით მე და შენ აქ დავრჩებოდით")[1] == ("either", "either")


def test_lines_of_other_length_have_no_halves_and_a_stanza_of_them_no_kind():
    assert verse.halves("სულო ბოროტო") == (5, ())
    assert verse.kind(["სულო ბოროტო", "ვინ მოგიხმო"]) == "other"


def test_a_stanza_with_clear_halves_of_both_kinds_is_mixed():
    assert verse.kind([*HIGH[:2], *LOW[:2]]) == "mixed"


def test_rhyme_is_what_all_lines_end_with():
    assert verse.rhyme(LOW) == ("ერითა", 3)
    assert verse.rhyme(HIGH) == ("ილი", 2)
    assert verse.rhyme(["ერთი კაცი", "ორი ხე"]) == ("", 0)


def test_stanzas_keep_their_place_and_leave_out_numbers_and_headings():
    body = "დასაწყისი\n\n1\n" + "\n".join(LOW) + "\n\n40.\n(ა) " + "\n".join(HIGH) + "\n\nსათაური"
    found = verse.stanzas(body)
    assert [len(s) for s in found] == [4, 4]
    assert [body[a:b] for a, b in found[0]] == LOW
    assert [body[a:b] for a, b in found[1]] == HIGH


def test_agreement_inside_stanzas_is_compared_with_chance():
    r = verse.agreement([HIGH, LOW] * 10, seed=1)
    assert r["one_kind"] == 1.0 and r["by_chance"] < 0.3


def test_headings_are_single_lines_between_stanzas_and_not_verses():
    body = "ამბავი მეფისა\n\n1\n" + "\n".join(LOW) + "\n\n▲ზევით დაბრუნება\n\n" + LOW[2] + "\n\n.\nწიგნი ფატმანისა\n\n2\n" + "\n".join(HIGH)
    assert [body[a:b] for a, b in verse.headings(body)] == ["ამბავი მეფისა", "წიგნი ფატმანისა"]
