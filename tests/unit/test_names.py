from gtrdh.characters import names as nm


def test_forms_of_a_name_with_their_case():
    p = nm.pattern("გიორგი", fixed=True)                               # the ი belongs to the stem
    for f, c in {"გიორგი": "nom", "გიორგიმ": "erg", "გიორგის": "dat/gen", "გიორგისთვის": "gen", "გიორგიც": "nom", "გიორგიმაც": "erg", "გიორგისა": "dat/gen", "გიორგიო": "voc"}.items():
        assert p(f) == c, f
    p = nm.pattern("არჩილი")
    for f, c in {"არჩილი": "nom", "არჩილმა": "erg", "არჩილმან": "erg", "არჩილს": "dat", "არჩილის": "gen", "არჩილისა": "gen", "არჩილო": "voc", "არჩილ": "bare", "არჩილად": "adv", "არჩილთან": "post", "არჩილზე": "post", "არჩილისგან": "gen"}.items():
        assert p(f) == c, f
    assert nm.pattern("ელენე")("ელენეს") == "dat/gen" and nm.pattern("ელენე")("ელენემ") == "erg" and nm.pattern("ელენე")("ელენის") == "gen"
    assert nm.pattern("შუშანიკ")("შუშანიკ") == "bare" and nm.pattern("შუშანიკ")("შუშანიკისი") == "gen"


def test_another_word_is_not_a_form_of_the_name():
    assert nm.pattern("არჩილი")("არჩილები") == "plural" and nm.pattern("არჩილი")("არჩევანი") is None and nm.pattern("კესო")("კესოვანი") is None


def test_mentions_take_the_longest_name_and_mark_doubt():
    words = "ამირან დარეჯანისძემან უთხრა ბადრის და ამირანს ხელმწიფე მოვიდა".split()
    cast = {"ამირანი": ["ამირანი", "ამირან დარეჯანისძე"], "ბადრი": ["ბადრი", "ხელმწიფე"], "მეფე": ["ხელმწიფე"]}
    m = nm.mentions(words, cast)
    assert [(x.first, x.last, x.names, x.case) for x in m] == [(0, 1, ("ამირანი",), "erg"), (3, 3, ("ბადრი",), "gen"), (5, 5, ("ამირანი",), "dat"), (6, 6, ("ბადრი", "მეფე"), "nom")]


def test_a_stem_in_i_is_learned_from_the_text():
    assert [m.case for m in nm.mentions("ბადრიმ უთხრა . უთხრა ბადრის".split(), {"ბადრი": ["ბადრი"]})] == ["erg", "dat/gen"]


def test_candidates_rank_names_above_words_known_elsewhere():
    text = ("გიორგიმ უთხრა ნინოს სახლი კარგია . ნინომ უპასუხა გიორგის კაცი მოვიდა . კაცმა ნახა სახლი . " * 6).split()
    known = {"კაცი": 900, "კაცმა": 300, "სახლი": 900, "უთხრა": 900, "უპასუხა": 300, "კარგია": 200, "მოვიდა": 500, "ნახა": 200}
    got = [r["name"] for r in nm.candidates(text, known)]
    assert set(got[:2]) == {"გიორგი", "ნინო"} and "კაცი" not in got


def test_candidates_without_other_texts_say_what_they_rest_on():
    text = ("გიორგიმ უთხრა ნინოს . ნინომ უპასუხა გიორგის . " * 3).split()
    r = nm.candidates(text, None)
    assert {"გიორგი", "ნინო"} <= {x["name"] for x in r} and all(x["log_ratio"] is None for x in r)


def test_old_names_act_without_an_ending():
    text = ("ჰრქუა ვარსქენ შუშანიკს სიტყუაჲ . მაშინ შუშანიკ თქუა და ვარსქენისი სახლი . შუშანიკისა დაჲ და ვარსქენს კაცმან . " * 3).split()
    known = {"ჰრქუა": 500, "სიტყუაჲ": 400, "მაშინ": 900, "თქუა": 900, "და": 9000, "სახლი": 500, "კაცმან": 500, "დაჲ": 100}
    assert {r["name"] for r in nm.candidates(text, known)} == {"ვარსქენ", "შუშანიკ"}


def test_an_ablative_is_not_an_acting_person():
    assert nm.candidates("სახლიდამ გავიდა . სახლიდამ მოვიდა .".split(), {"გავიდა": 9, "მოვიდა": 9}) == []
