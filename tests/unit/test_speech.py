"""Speech passages. All examples were written for the tests."""
from gtrdh.narrative.speech import find


def got(text):
    return [(text[s.start:s.end], s.sign) for s in find(text)]


def clause(text, i=0):
    s = find(text)[i]
    return (text[s.clause[0]:s.clause[1]], s.verb) if s.clause else None


def test_quotes_of_every_kind():
    for a, b in ("„“", "“”", "””", "«»", '""', "„”"):
        t = f"მაშინ ჰრქუა მას ძმამან: {a}სადა ხარ, ძმაო?{b} და წარვიდა."
        assert got(t) == [("სადა ხარ, ძმაო?", "quotes")], a + b
        assert clause(t) == ("მაშინ ჰრქუა მას ძმამან", "ჰრქუა")


def test_the_reporting_clause_may_follow():
    t = "„მოვდივარ“, - უთხრა გიორგიმ ნინოს. მერე გავიდა."
    assert got(t) == [("მოვდივარ", "quotes")] and clause(t) == ("უთხრა გიორგიმ ნინოს", "უთხრა")


def test_a_quoted_name_is_not_speech():
    assert got("იგი კითხულობდა „დილას“ და იცინოდა მერე.") == [] and got("გაზეთი „ახალი დრო“ მოიტანეს.") == []


def test_speech_inside_speech_with_one_closing_mark():
    t = "თქუა: “მივედით და არქუთ: “შენ ხარ ძმაჲ ჩემი”. და წარვიდეს."
    s = find(t)
    assert [(t[x.start:x.end], x.level) for x in s] == [("მივედით და არქუთ: “შენ ხარ ძმაჲ ჩემი", 1), ("შენ ხარ ძმაჲ ჩემი", 2)]


def test_an_unclosed_quote_ends_with_its_paragraph():
    t = "თქვა: „წავიდეთ აქედან ჩქარა.\n\nმეორე დღეს მოვიდნენ."
    s = find(t)
    assert [(t[x.start:x.end], x.closed) for x in s] == [("წავიდეთ აქედან ჩქარა.", False)]


def test_turns_with_a_dash_and_the_narrators_remark():
    t = "ნინო მოვიდა.\n\n- სად იყავი? - ჰკითხა გიორგიმ ნინოს. - გელოდი!\n\n- სახლში ვიყავი, - წყნარად მიუგო ქალმა.\n\n- კარგი."
    assert got(t) == [("სად იყავი?", "dash"), ("გელოდი!", "dash"), ("სახლში ვიყავი,", "dash"), ("კარგი.", "dash")]
    assert clause(t, 0) == ("ჰკითხა გიორგიმ ნინოს.", "ჰკითხა") and clause(t, 1) == clause(t, 0) and clause(t, 2)[1] == "მიუგო" and clause(t, 3) is None
    assert [s.turn for s in find(t)] == [1, 1, 2, 3]


def test_a_dash_inside_a_turn_is_not_always_a_remark():
    t = "- ჩემი სახლი, - ძველი სახლი, - დაიწვა."
    assert got(t) == [("ჩემი სახლი, - ძველი სახლი, - დაიწვა.", "dash")]


def test_a_clause_with_a_colon_in_the_paragraph_before():
    t = "გიორგიმ ხმამაღლა დაიძახა:\n\n- მოდით აქ!"
    assert clause(t) == ("გიორგიმ ხმამაღლა დაიძახა", "დაიძახა")


def test_the_particle_o_closes_reported_words():
    t = "ჰკითხა აბრამ ამირანს: სად წახვალ, ანუ რად იარები-ო? გაიცინა მან. კვლა უბრძანა: წადით და მონახეთ-ო."
    assert got(t) == [("სად წახვალ, ანუ რად იარები-ო", "particle"), ("წადით და მონახეთ-ო", "particle")]
    assert clause(t)[1] == "ჰკითხა"


def test_you_is_not_the_verb_to_say():
    t = "და თქუენ: “არა მოხუალთ ამიერ ჩუენდა”."
    assert find(t)[0].verb is None


def test_a_remark_that_ends_with_a_colon_opens_the_next_piece():
    t = "- ბიძია! - უთხრა მან ონისეს: - რატომ მოხვედი? - მარინე ტიროდა და ამბობდა."
    assert got(t) == [("ბიძია!", "dash"), ("რატომ მოხვედი?", "dash")]


def test_a_mark_after_a_colon_opens_even_with_a_space():
    assert got("და ესრეთ მიჰრქუა:” ესე კაცნი ჩუენისა რჩულისანი იყვნეს”.") == [(" ესე კაცნი ჩუენისა რჩულისანი იყვნეს", "quotes")]


def test_a_story_is_not_a_verb_of_speech():
    assert got('რა დაიჩემა ეს "პოეტი", მე მოთხრობა დავწერე.') == []


def test_two_commas_open_a_quotation():
    assert got('მან იყვირა: ,,მამგვარეთ და მამგვარეთ, ნინო!" და გავიდა.') == [("მამგვარეთ და მამგვარეთ, ნინო!", "quotes")]


def test_a_dash_after_a_colon_inside_a_paragraph_opens_speech():
    t = "ერთხელ მაგდამ უთხრა ქეთოს: — იცი, შვილო, რა მოხდა? — ჰკითხა კიდევ.\n\nსახლი ორი იყო: — დიდი და პატარა."
    assert got(t) == [("იცი, შვილო, რა მოხდა?", "dash")] and clause(t)[1] == "უთხრა"
