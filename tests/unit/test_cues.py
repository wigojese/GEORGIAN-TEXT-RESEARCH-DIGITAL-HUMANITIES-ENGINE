from gtrdh.narrative import cues


def kinds(t):
    return {c["cue"]: t[c["start"]:c["end"]] for c in cues.find(t)}


def test_cues_are_found_with_their_places():
    k = kinds("მეორე დღეს მოვიდა. თურმე იცოდა. გაახსენდა ბავშვობა. მკითხველო, ნუ გეწყინება. აქ დავტოვოთ და დავბრუნდეთ.")
    assert k["time"] == "მეორე დღეს" and k["evidential"] == "თურმე" and k["looking_back"].startswith("გაახსენდა") and k["reader"] == "მკითხველო" 


def test_words_that_only_look_alike_are_left_alone():
    assert kinds("მკითხველები დაბრუნდნენ. დღესასწაული იყო.") == {}


def test_first_and_second_person_are_counted_by_pronouns():
    k = [c["cue"] for c in cues.find("მე წავედი. შენ დარჩი. ჩემი სახლი აქ იყო.")]
    assert k.count("first_person") == 2 and k.count("second_person") == 1
