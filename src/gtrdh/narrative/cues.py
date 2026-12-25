"""Words that often go with a feature of narration. A cue is a place to look at, not the feature itself."""
import re

L, R = r"(?<![ა-ჵ-])", r"(?![ა-ჵ])"
CUES = {
    "time": L + r"(?:(?:ერთ|მეორე|მესამე|იმავე|ამავე|იმ|რამდენიმე|რამდენსამე)\s+(?:დღეს|დღის|დღესა|დილას|დილით|ღამეს|ღამესა|საღამოს|წელს|წელსა|კვირას|თვეს|ხანს|ხნის|დროს)|გათენდა|დაღამდა|მოსაღამოვდა|დილით|საღამოს|ღამით|მაშინ|მას ჟამსა(?: შინა)?|შემდეგ|ბოლოს|გუშინ|დღეს|ხვალ|შარშან|გაისად)" + R,
    "looking_back": L + r"(?:გაახსენდ|მოაგონდ|მოიგონ|იგონებ|ახსოვ|მახსოვ|გაიხსენ|მოეგონ|აგონდებ)[ა-ჵ]*|" + L + r"(?:წინათ|უწინ|ოდესღაც|ერთ დროს|ბავშვობისას|ბავშვობაში|წინა დღით|წინა ღამით|ადრე)" + R,
    "looking_forward": L + r"(?:მალე|მერმე|მომავალში|როგორც შემდეგ|როგორც ქვემოთ|როგორც ვნახავთ|ვიხილოთ)" + R,
    "evidential": L + r"თურმე(?:ც)?" + R,
    "reader": L + r"(?:მკითხველო|მკითხველნო|ჩემო მკითხველო|საყვარელო მკითხველო|ბატონო მკითხველო|მსმენელო|მსმენელნო|ისმინეთ|იცოდეთ|გულისხმა-ყავთ|მოგითხრობთ|გიამბობთ|გიამბოთ|გაუწყოთ|გაუწყებთ|გითხრათ|მოგახსენებთ|მოგახსენოთ)" + R,
    "first_person": L + r"(?:მე|მეც|ჩვენ|ჩუენ|ჩვენც|ჩემ(?:ი|მა|მან|ს|სა|ის|ისა|ო|ით|თვის|თჳს|თან|ზე|გან|ში|ნი|თა)?|ჩ(?:ვ|უ)ენ(?:ი|მა|მან|ს|სა|ის|ისა|ო|ით|თვის|თჳს|თან|ზე|გან|ში|ნი|თა))" + R,
    "second_person": L + r"(?:შენ|შენც|თქვენ|თქუენ|თქვენც|შენ(?:ი|მა|მან|ს|სა|ის|ისა|ო|ით|თვის|თჳს|თან|ზე|გან|ში|ნი|თა)|თქ(?:ვ|უ)ენ(?:ი|მა|მან|ს|სა|ის|ისა|ო|ით|თვის|თჳს|თან|ზე|გან|ში|ნი|თა))" + R,
}
NOTES = {"time": "expression of time", "looking_back": "remembering or an earlier time: may open an analepsis", "looking_forward": "a later time: may open a prolepsis", "evidential": "the narrator did not witness it, or a character finds out",
         "reader": "address to a reader or listener", "first_person": "pronoun of the first person", "second_person": "pronoun of the second person"}
_ALL = {k: re.compile(v) for k, v in CUES.items()}


def find(text: str) -> list[dict]:
    return sorted(({"cue": k, "start": m.start(), "end": m.end()} for k, p in _ALL.items() for m in p.finditer(text)), key=lambda c: (c["start"], c["cue"]))
