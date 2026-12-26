"""The forms a result can take. A form is a drawing of a stored result: changing it never changes the analysis.

A family is a kind of question. Its forms read the same data, so a reader can move from one to another and keep the selection.
"""
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Control:
    """One thing the reader can change. `role` keeps apart what is easily confused: the look, and what is left out."""
    name: str
    label: str
    kind: str                          # one, many, number, place: a place is pressed in the picture and has no list
    role: str                          # look, filter
    values: tuple = ()                 # (value, label) if they are always the same; otherwise the data gives them under `source`
    source: str = ""
    low: float = 0
    high: float = 0
    default: object = None


@dataclass(frozen=True)
class Form:
    code: str
    family: str
    name: str
    shows: str
    hides: str
    encodings: dict
    needs: dict                        # table of the run -> columns
    controls: tuple
    actions: str                       # what a press, a key and a finger do
    phone: str
    scale: str
    outlined: bool = False             # marks have a dark outline, so pale colours stay visible
    travels: bool = False              # can follow the scroll through the text, letter by letter
    extra: tuple = field(default=())   # keys of the data without which the form cannot be drawn


FAMILIES = {
    "characters": {"name": "პერსონაჟები", "question": "ვინ როდის ჩნდება და ვისთან ერთად?", "methods": ("network",), "runs": 1},
    "style": {"name": "სტილი", "question": "რომელი ტექსტები იყენებს ხშირ სიტყვებს ერთნაირად?", "methods": ("style",), "runs": 1},
    "words": {"name": "სიტყვები პერიოდებში", "question": "რომელ პერიოდში რამდენად ხშირია სიტყვა?", "methods": ("word",), "runs": 12},
    "echoes": {"name": "საერთო ადგილები", "question": "ტექსტის რომელი სიტყვები მეორდება სხვა ტექსტებში?", "methods": ("reuse",), "runs": 1},
}
CLASSES = (("exact_quotation", "ზუსტი"), ("near_quotation", "თითქმის ზუსტი"), ("paraphrase", "სხვა სიტყვებით"), ("shared_expression", "საერთო გამოთქმა"))
_who = Control("who", "პერსონაჟი", "one", "filter", source="names")
_unit = Control("unit", "თავი", "one", "filter", source="units")
_kinds = Control("kinds", "კავშირის სახე", "many", "filter", CLASSES)
_text = Control("text", "ტექსტი", "one", "filter", source="texts")
_by = Control("by", "დაჯგუფება", "one", "look", source="labels", default="period")

_passage = Control("passage", "საერთო ადგილი", "place", "filter", source="passages")

FORMS = {f.code: f for f in (
    Form("levels", "characters", "მთლიანიდან სტროფამდე",
         "სად წერია სახელები მთელ ტექსტში, თავში და ერთ აბზაცში", "ვინ იგულისხმება იქ, სადაც სახელი არ წერია. ღია უჯრა უხსენებელს ნიშნავს და არა ცარიელ ადგილს",
         {"სვეტი": "თავი", "უჯრა": "ერთი აბზაცი, ზემოდან ქვემოთ რიგით", "ფერი": "ვინ არის ნახსენები", "ღია უჯრა": "სახელი არ წერია"},
         {"characters": ("character", "mentions")}, (_unit, _who, Control("stanza", "აბზაცი", "place", "filter", source="paragraphs")),
         "დაჭერა თავზე ხსნის მის აბზაცებს, დაჭერა აბზაცზე ხსნის ტექსტს. Escape ერთი საფეხურით უკან აბრუნებს, ისრები მეზობელზე გადადის", "თავები სამ რიგად დგას", "სვეტის სიმაღლე აბზაცების რაოდენობაა", extra=("everything", "units")),
    Form("falls", "characters", "სახაზავიდან გმირებამდე",
         "სად იხსენიება თითოეული პერსონაჟი ტექსტის დასაწყისიდან ბოლომდე", "ვინ ვის ელაპარაკება. ნაცვალსახელები არ ითვლება, ამიტომ ხსენება ნამდვილზე ნაკლებია",
         {"ხაზის დასაწყისი": "ადგილი ტექსტში", "ხაზის ბოლო": "პერსონაჟი", "წრის ფართობი": "ხსენებათა რაოდენობა", "ფერი": "მკვლევრის ჯგუფი"},
         {"characters": ("character", "mentions")}, (_unit, _who), "დაჭერა თავზე ან პერსონაჟზე არჩევს მას. ისრები თავიდან თავზე გადადის, Escape უკან აბრუნებს",
         "პერსონაჟები ქვემოთ ლაგდება, სახაზავი მთელ სიგანეზე რჩება", "სახაზავი: ასო-ნიშნები ტექსტის დასაწყისიდან. ფართობი ნულიდან იწყება", travels=True),
    Form("matrix", "characters", "ვინ ვისთან ერთად",
         "რამდენ აბზაცში დგას ორი სახელი ერთად და მეტია თუ არა ეს შემთხვევითზე", "როდის მოხდა ეს. ერთ აბზაცში დგომა მეგობრობას ან საუბარს არ ნიშნავს",
         {"სტრიქონი და სვეტი": "ორი პერსონაჟი", "კვადრატის ფართობი": "საერთო აბზაცების რაოდენობა", "შევსება": "შემთხვევითზე მეტია (p < 0,05)", "მხოლოდ კონტური": "შემთხვევითისგან არ განსხვავდება"},
         {"pairs": ("unit", "pair", "together", "expected", "p"), "characters": ("character", "mentions")}, (_who, Control("with", "ვისთან ერთად", "one", "filter", source="names"), Control("least", "უმცირესი რაოდენობა", "number", "filter", low=1, high=20, default=1)),
         "დაჭერა კვადრატზე აჩვენებს აბზაცებს, სადაც ორივე სახელი დგას", "ცხრილის ნაცვლად არჩეული პერსონაჟის სია", "ფართობი ნულიდან იწყება"),
    Form("bodies", "style", "ტექსტის სხეული",
         "რომელ სიტყვას იყენებს ტექსტი სხვებზე ხშირად ან იშვიათად", "ვინ არის ავტორი. სიახლოვე ავტორობას არ ამტკიცებს",
         {"ფიგურა": "ერთი სიტყვა, ყოველთვის ერთსა და იმავე ადგილას", "ფართობი": "სიხშირე ტექსტში", "ფერი": "საშუალოზე იშვიათი ან ხშირი", "რიგი": "მანძილი არჩეული ტექსტიდან"},
         {"distances": ("a", "b", "distance"), "texts": ("document", "title", "words"), "features": ("feature",)}, (Control("centre", "შესადარებელი ტექსტი", "one", "look", source="texts", default=0), _text, Control("word", "სიტყვა", "one", "filter", source="words")),
         "დაჭერა ტექსტზე ხსნის მის სიტყვებს, დაჭერა სიტყვაზე აჩვენებს მას ყველა ტექსტში", "სამი ტექსტი ერთ რიგში", "ფართობი ნულიდან იწყება, ფერი საშუალოდან ორივე მხარეს იზომება", extra=("counts",)),
    Form("distances", "style", "მანძილების ცხრილი",
         "ყოველი ორი ტექსტის მანძილი ერთმანეთისგან", "რომელი სიტყვები ქმნის ამ მანძილს",
         {"სტრიქონი და სვეტი": "ორი ტექსტი", "ფერის სიმუქე": "მანძილი: მუქი ახლოა", "რიცხვი": "მანძილი"},
         {"distances": ("a", "b", "distance"), "texts": ("document", "title", "words")}, (Control("centre", "შესადარებელი ტექსტი", "one", "look", source="texts", default=0),), "დაჭერა სახელზე ამ ტექსტის მიხედვით ალაგებს ცხრილს",
         "ცხრილის ნაცვლად არჩეული ტექსტის რიგი", "ფერი უმცირესი მანძილიდან უდიდესამდე, ნულიდან არ იწყება"),
    Form("map", "style", "რუკა და ნამდვილი მანძილი",
         "ყველა ტექსტი ერთ სიბრტყეზე, ტექსტის არჩევისას კი მისი ზუსტი მანძილი დანარჩენებამდე", "დანარჩენი განზომილებები: რუკაზე სხვაობის მხოლოდ ნაწილი ეტევა, ამიტომ შედარებისთვის ტექსტი აირჩიეთ",
         {"ადგილი რუკაზე": "ორი მთავარი ღერძი", "დაშორება შუაგულიდან": "ზუსტი მანძილი არჩეულ ტექსტამდე", "ფერადი ფიგურები": "სიტყვები, როგორც ტექსტის სხეულში"},
         {"distances": ("a", "b", "distance"), "texts": ("document", "title", "words", "x", "y")}, (Control("centre", "მანძილი ამ ტექსტიდან", "one", "look", source="texts"),),
         "დაჭერა ტექსტზე შუაში აყენებს მას", "იგივე, მოკლე სახელებით", "რგოლები მანძილის თანაბარი საფეხურებია ნულიდან", extra=("share", "words")),
    Form("dial", "words", "ორმხრივი რკალი",
         "როგორ იცვლება ორი სიტყვის ან სიტყვათა ჯგუფის სიხშირე პერიოდიდან პერიოდში", "ცალკეული ტექსტები და პერიოდებს შორის დარჩენილი დრო",
         {"წრე": "პერიოდი, შიგნით ძველი, გარეთ ახალი", "კუთხე": "სიხშირე 10 000 სიტყვაზე", "მხარე": "მარცხნივ პირველი, მარჯვნივ მეორე სიტყვა", "ფერი": "პერიოდი"},
         {"by_text": ("document", "count", "words")}, (Control("left", "მარცხნივ", "many", "look", source="words"), Control("right", "მარჯვნივ", "many", "look", source="words"), Control("part", "პერიოდი", "one", "filter", source="parts"), _by),
         "დაჭერა პერიოდზე ცვლის მაგალითს", "რიცხვები რკალის ქვემოთ", "კუთხე ნულიდან იწყება, მასშტაბი ორივე მხარეს ერთია", outlined=True),
    Form("strips", "words", "ყოველი ტექსტი ცალკე",
         "რამდენად ხშირია სიტყვა თითოეულ ტექსტში, პერიოდების მიხედვით", "წლები: ტექსტებს თარიღი არ აქვს, ამიტომ პერიოდს შიგნით რიგი სიხშირისაა",
         {"სვეტი": "პერიოდი", "წრის სიმაღლე": "სიხშირე 10 000 სიტყვაზე", "წრის ფართობი": "ტექსტის სიგრძე", "ხაზი": "პერიოდის საერთო სიხშირე"},
         {"by_text": ("document", "count", "words")}, (Control("word", "სიტყვა", "one", "filter", source="words", default=0), _text, _by), "დაჭერა წრეზე აჩვენებს ადგილს ტექსტში",
         "პერიოდები ერთმანეთის ქვეშ დგას", "სიმაღლე ნულიდან იწყება"),
    Form("lines", "echoes", "თვითონ ტექსტი",
         "ტექსტის რომელი სიტყვები მეორდება და სად", "ვინ ვისგან აიღო. თანხვედრა სესხებას არ ამტკიცებს",
         {"ფერი": "მეორე ტექსტის პერიოდი", "სისქე და ხაზი": "კავშირის სახე", "რიგი": "ადგილი ტექსტში"},
         {"passages": ("document", "start", "end", "other_document", "other_start", "other_end", "class", "shared_words")}, (_text, _kinds), "დაჭერა ფერად სიტყვაზე ხსნის მეორე ტექსტის ადგილს",
         "მეორე ტექსტის ადგილი აბზაცის ქვეშ", "მხოლოდ რიგი, მანძილს მნიშვნელობა არ აქვს"),
    Form("parallel", "echoes", "ორი ტექსტი გვერდიგვერდ",
         "რომელი სიტყვა რომელს შეესაბამება ერთ საერთო ადგილას და რა შეიცვალა", "რატომ შეიცვალა. სხვაობა ავტორისაც შეიძლება იყოს, გადამწერისაც და გამოცემისაც",
         {"მსხვილი სიტყვა": "ორივე ტექსტში ერთნაირად წერია", "ხაზგასმული სიტყვა": "მსგავსია, მაგრამ სხვანაირად წერია", "ხაზი": "რომელი რომელს შეესაბამება"},
         {"passages": ("document", "start", "end", "other_document", "other_start", "other_end", "class", "shared_words")}, (_text, _kinds, _passage), "ღილაკები შემდეგ ადგილზე გადადის",
         "ტექსტები ერთმანეთის ქვეშ დგას, ხაზების გარეშე", "მხოლოდ რიგი, მანძილს მნიშვნელობა არ აქვს"),
    Form("bridges", "echoes", "ადგილიდან ადგილამდე",
         "ერთი ტექსტის რომელი ადგილი მეორის რომელ ადგილს ემთხვევა", "თვითონ სიტყვები, სანამ ხაზს არ დააჭერთ",
         {"მარცხენა ზოლი": "მთავარი ტექსტი თავიდან ბოლომდე", "მარჯვენა ზოლები": "სხვა ტექსტები, თითოეული მთელ სიგრძეზე", "ხაზი": "საერთო ადგილი", "ხაზის სახე": "კავშირის სახე"},
         {"passages": ("document", "start", "end", "other_document", "other_start", "other_end", "class", "shared_words")}, (_text, _kinds, _passage), "დაჭერა ხაზზე ორივე ადგილს აჩვენებს, დაჭერა ტექსტზე მხოლოდ მის ხაზებს ტოვებს",
         "იგივე ხედი ვიწრო სახელებით", "ყოველი ზოლი საკუთარი ტექსტის სიგრძეა: 0-დან 100 პროცენტამდე", travels=True),
)}


def of_family(family: str) -> list[Form]:
    return [f for f in FORMS.values() if f.family == family]


def family_of(method: str) -> str | None:
    return next((k for k, f in FAMILIES.items() if method in f["methods"]), None)


def catalogue() -> dict:
    """What the page needs to know. The drawings themselves are in static/."""
    return {"families": FAMILIES, "forms": {k: asdict(f) for k, f in FORMS.items()}}
