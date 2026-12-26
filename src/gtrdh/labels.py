"""Georgian wording for the interface and for reports: methods, columns, classes, warnings."""
import re
from typing import NamedTuple


class Label(NamedTuple):
    name: str
    question: str
    limits: str


METHODS = {
    "words": Label("სიტყვების სია", "რამდენჯერ გვხვდება თითოეული სიტყვა და რამდენად თანაბრად?", "ერთი სიტყვის ფორმები ცალ-ცალკე ითვლება, თუ ლემები არ არის მოთხოვნილი. თანაბრობა იმაზეა დამოკიდებული, რა ნაწილებად დაიყო ტექსტი."),
    "word": Label("ერთი სიტყვა", "სად და რამდენჯერ გვხვდება ეს სიტყვა?", "ომონიმები ერთმანეთისგან არ გაირჩევა."),
    "lexis": Label("ლექსიკის მრავალფეროვნება", "რამდენად მრავალფეროვანია ლექსიკა და რა სიგრძისაა სიტყვები და წინადადებები?", "ძველ ტექსტებში წინადადების სიგრძე რედაქტორის პუნქტუაციას ზომავს."),
    "phrases": Label("განმეორებული ფრაზები", "სიტყვების რომელი მიმდევრობა მეორდება?", "შეცვლილი ან გაწყვეტილი განმეორება არ მოიძებნება."),
    "verse": Label("მარცვლები, შაირი და რითმა", "როგორ არის აგებული სტროფები?", "თექვსმეტმარცვლიანი შაირისთვისაა შექმნილი. მახვილი ტექსტში არ წერია და პროგრამა არ ვარაუდობს. არაზუსტი რითმა არ მოიძებნება."),
    "collocates": Label("სიტყვის მეზობლები", "რომელი სიტყვები დგას ამ სიტყვის ახლოს მოსალოდნელზე ხშირად?", "ლოგარითმული ალბათობა სიტყვებს დამოუკიდებლად მიიჩნევს და მხოლოდ საორიენტაციოა."),
    "keywords": Label("ჯგუფის დამახასიათებელი სიტყვები", "რომელი სიტყვებია დამახასიათებელი ტექსტების ერთი ჯგუფისთვის დანარჩენებთან შედარებით?", "თუ ტექსტი ცოტაა, შედეგი მხოლოდ აღწერაა."),
    "style": Label("ტექსტების სიახლოვე სტილით", "რომელი ტექსტებია ერთმანეთის მსგავსი არჩეული ნიშნებით?", "აჩვენებს მსგავსებას და არა ავტორობას. ხე ჯგუფებს ყოველთვის დახატავს, თუნდაც ისინი არ არსებობდეს."),
    "authorship": Label("საკამათო ტექსტის შედარება ცნობილ ავტორებთან", "ცნობილი ავტორებიდან რომელთან არის ტექსტი შეთავსებადი, თუ საერთოდ არის?", "დასკვნა მხოლოდ ამ კორპუსის ფარგლებში მოქმედებს. ძველ ქართულზე არ შემოწმებულა."),
    "rolling": Label("უახლოესი ავტორი ტექსტის გასწვრივ", "იცვლება თუ არა უახლოესი ავტორი ტექსტის შიგნით?", "მეზობელი მონაკვეთები ერთმანეთს ფარავს და დამოუკიდებელი არ არის."),
    "speech": Label("პირდაპირი მეტყველება", "სად ლაპარაკობენ პერსონაჟები და რამდენს?", "ნიშნის გარეშე დარჩენილი და ირიბი მეტყველება არ მოიძებნება. ციტირებული წერილი, ლექსი და ფიქრი მეტყველებად ითვლება."),
    "divisions": Label("სათაურები და სავარაუდო საზღვრები", "სად შეიძლება გაიყოს ტექსტი?", "შემოწმებულია თითქმის მხოლოდ ახალ პროზაზე. სამი წინადადებიდან ორი ავტორისეულ თავს ასცდა."),
    "narrative": Label("თხრობის რუკა", "როგორ იცვლება მეტყველება, ტემპი და თხრობის ნიშნები ტექსტის გასწვრივ?", "მთხრობელს, თხრობის დონეს, ხედვის წერტილსა და დროის რიგს პროგრამა ვერ ცნობს. ეს მკითხველის ნიშნებიდან მოდის."),
    "grammar": Label("მეტყველების ნაწილები და ფორმები", "რომელ გრამატიკულ ფორმებს იყენებს ტექსტი, რამდენადაც ცნობილია?", "შავი ვარიანტია ყველა პერიოდისთვის, სანამ ადამიანი არ შეამოწმებს."),
    "names": Label("სახელების კანდიდატები", "რომელი სიტყვები შეიძლება იყოს პირის სახელი?", "პირს, ხალხსა და ადგილს ერთმანეთისგან არ არჩევს. არჩევანი ადამიანისაა."),
    "characters": Label("პერსონაჟები ტექსტის გასწვრივ", "სად ჩნდება, მოქმედებს და ლაპარაკობს თითოეული პერსონაჟი?", "ნაცვალსახელები და გამოტოვებული ქვემდებარე არ ითვლება. მოსაუბრე მხოლოდ მაშინ არის ცნობილი, როცა ავტორი ასახელებს."),
    "kinship": Label("ნათესაობის სიტყვები სახელებთან", "რომელი ადგილები შეიძლება ასახელებდეს ნათესაობას?", "პოულობს მხოლოდ ყველაზე მარტივ გამოთქმას."),
    "network": Label("ვინ ჩნდება ერთად", "რომელი პერსონაჟები დგანან ერთ მონაკვეთში და აჭარბებს თუ არა ეს შემთხვევითს?", "ურთიერთობის სახეობაზე არაფერს ამბობს. ახლომდებარე მონაკვეთები დამოუკიდებელი არ არის."),
    "themes": Label("თემები და მოტივები სიტყვების სიით", "სად და რამდენად ხშირად გვხვდება ამ სიის სიტყვები?", "პოულობს სიტყვებს და არა იდეებს. მეტაფორა და ირონია არ გაირჩევა."),
    "topics": Label("ერთად მდგარი სიტყვების ჯგუფები", "სიტყვების რომელი ჯგუფები ბრუნდება ერთად?", "სახელს არაფერს არქმევს. დამოკიდებულია ჯგუფების რაოდენობასა და მომზადებაზე. ფორმები პირველ ასოებამდეა შემოკლებული."),
    "likeness": Label("მსგავსი ლექსიკის მონაკვეთები", "სხვადასხვა ტექსტის რომელი ნაწილები იყენებს ყველაზე მსგავს სიტყვებს?", "ზომავს მხოლოდ ლექსიკას და არა მნიშვნელობას ან სესხებას."),
    "reuse": Label("ტექსტების საერთო ადგილები", "რომელ ადგილებში დგას ერთი და იგივე სიტყვები ერთი და იმავე რიგით?", "სხვა სიტყვებით გადმოცემა და თარგმანი არ მოიძებნება. მოკლე ციტატა ხშირი სიტყვებით გამოგვრჩება."),
    "collation": Label("ხელნაწერებისა და გამოცემების შედარება", "სად განსხვავდება ერთი ნაწარმოების მოწმეები?", "პუნქტუაცია არ დარდება. კლასს მხოლოდ ასოები განსაზღვრავს."),
}
SETTINGS = {
    "unit": "რა ითვლება (form ფორმა, lemma ლემა)", "min_count": "უმცირესი რაოდენობა", "division": "ტექსტის ნაწილი (0 მთელი)", "word": "სიტყვა", "any_spelling": "ძველი მართლწერაც", "window": "ფანჯარა, სიტყვა", "shortest": "უმოკლესი, სიტყვა", "longest": "უგრძესი, სიტყვა",
    "span": "მანძილი სიტყვებში", "label": "რით დაჯგუფდეს", "target": "რომელი ჯგუფი", "one_vote_per": "ერთი ხმა თითო", "segment": "მონაკვეთი, სიტყვა", "min_texts": "უმცირესი ტექსტების რაოდენობა", "permutations": "გადანაცვლებების რაოდენობა", "limit": "უდიდესი სია",
    "features": "ნიშნები", "distance": "მანძილის საზომი", "linkage": "ხის აგების წესი", "culling": "რამდენ ტექსტში უნდა იყოს ნიშანი", "sample": "თანაბარი ნიმუში (0 მთელი)", "iterations": "რაუნდების რაოდენობა", "step": "ბიჯი, სიტყვა", "count": "საზღვრების რაოდენობა (0 თავად)",
    "units": "მონაკვეთები", "marks": "მკითხველის ნიშნები", "cast": "პერსონაჟთა სია (0 ბოლო)", "together": "რა ნიშნავს ერთად", "slices": "ნაწილები დროის მიხედვით", "min_mentions": "უმცირესი ხსენება", "resamples": "განმეორებითი ნიმუშები", "list": "სიტყვების სია (0 ბოლო)", "parts": "ნაწილები",
    "characters": "პერსონაჟებთან ერთად", "model": "მოდელი", "topics": "ჯგუფების რაოდენობა", "stretch": "მონაკვეთი, სიტყვა", "letters": "სიტყვის პირველი ასოები", "frequent": "გამოტოვებული ხშირი სიტყვები", "about": "მხოლოდ ეს ტექსტი (0 ყველა)", "other_authors_only": "მხოლოდ სხვა ავტორები",
}
FIELDS = {
    "title": "სათაური", "alternative_title": "სხვა სათაურები", "author": "ავტორი", "attributed_author": "მიწერილი ავტორი", "author_confidence": "ავტორობის სანდოობა", "composition_date": "შექმნის თარიღი", "date_range": "თარიღის ფარგლები", "manuscript_date": "ხელნაწერის თარიღი",
    "publication_date": "გამოცემის თარიღი", "language": "ენა", "historical_period": "ენის პერიოდი", "genre": "ჟანრი", "subgenre": "ქვეჟანრი", "original_or_translation": "ორიგინალი თუ თარგმანი", "source_language": "საიდან ითარგმნა", "target_language": "რა ენაზე ითარგმნა",
    "manuscript_witnesses": "ხელნაწერები", "edition": "გამოცემა", "editor": "რედაქტორი", "publisher": "გამომცემელი", "archive": "საცავი", "shelfmark": "ნომერი საცავში", "provenance": "ხელნაწერის ისტორია", "geographic_origin": "შექმნის ადგილი", "transcription_type": "გადმოწერის სახე",
    "normalization_status": "უკვე გასწორებული მართლწერა", "source_url": "წყაროს მისამართი", "license": "ლიცენზია", "rights_holder": "უფლებების მფლობელი", "text_quality": "ციფრული ტექსტის ხარვეზები", "notes": "შენიშვნები",
}
VALUES = {
    "largest difference in every shuffle": "ყოველი არევის უდიდეს სხვაობასთან შედარებით",
    "known": "ცნობილი", "uncertain": "სავარაუდო", "disputed": "სადავო", "unknown": "უცნობი", "not_applicable": "არ ეხება", "certain": "სანდო", "probable": "სავარაუდო", "possible": "შესაძლო",
    "old": "ძველი", "middle": "საშუალი", "new": "ახალი", "modern": "თანამედროვე", "experimental": "საცდელი", "tested": "შემოწმებული", "validated": "დადასტურებული",
    "exact_quotation": "ზუსტი დამთხვევა", "near_quotation": "თითქმის ზუსტი", "shared_expression": "საერთო გამოთქმა", "paraphrase": "შეცვლილი გადმოცემა", "shared_motif": "საერთო მოტივი", "common_source": "საერთო წყარო", "translation": "თარგმანი", "possible_borrowing": "შესაძლო სესხება", "demonstrable_borrowing": "დამტკიცებული სესხება",
    "reference": "საყრდენი", "orthographic": "მართლწერა", "morphological": "ფორმა", "lexical": "სხვა სიტყვა", "absent_here": "აქ არ არის", "order": "სიტყვების რიგი", "unclassified": "დაუდგენელი",
    "consistent": "შეთავსებადია", "inconsistent": "არც ერთთან არ არის შეთავსებადი", "undecided": "გადაუწყვეტელია", "proposed": "შეთავაზებული", "confirmed": "დადასტურებული ადამიანის მიერ", "rejected": "უარყოფილი", "revised": "გადასინჯული",
    "holds": "მყარი", "weak": "სუსტი", "one author": "ერთი ავტორისა", "theme": "თემა", "motif": "მოტივი", "place": "ადგილი", "diplomatic": "წყაროს მიხედვით", "corrected": "შესწორებული", "normalized": "გამარტივებული", "analytical": "საანალიზო", "dash": "ტირე", "quotes": "ბრჭყალები", "particle": "ნაწილაკი -ო",
    "time": "დროის გამოთქმა", "looking_back": "მოგონება", "looking_forward": "წინ გახედვა", "evidential": "გაგონილი", "reader": "მიმართვა მკითხველს", "expression of time": "დროის გამოთქმა", "remembering or an earlier time: may open an analepsis": "მოგონება ან ადრინდელი დრო, შეიძლება ანალეფსისს ხსნიდეს",
    "a later time: may open a prolepsis": "მომდევნო დრო, შეიძლება პროლეფსისს ხსნიდეს", "the narrator did not witness it, or a character finds out": "მთხრობელს თვითონ არ უნახავს, ან პერსონაჟი რაღაცას იგებს", "address to a reader or listener": "მიმართვა მკითხველს ან მსმენელს",
    "paragraphs": "აბზაცები", "chapters": "თავები", "words:100": "100-სიტყვიანი მონაკვეთები", "auto": "თავად", "form": "ფორმა", "lemma": "ლემა", "title": "წოდება", "surname ending": "გვარის დაბოლოება", "kinship word": "ნათესაობის სიტყვა", "part of speech": "მეტყველების ნაწილი",
    "new vocabulary": "ახალი ლექსიკა", "a long paragraph": "გრძელი აბზაცი", "the narrator speaks after a break": "მთხრობელი ლაპარაკობს შესვენების შემდეგ", "little in common with the paragraphs before": "წინა აბზაცებთან საერთო ცოტაა", "time expression": "დროის გამოთქმა", "does not begin with a word that points back": "უკან მიმანიშნებელი სიტყვით არ იწყება",
    "prose": "პროზა", "drama": "დრამა", "poetry": "პოეზია", "hagiography": "ჰაგიოგრაფია", "epic": "ეპოსი", "hymn": "საგალობელი", "period": "პერიოდი", "author": "ავტორი", "genre": "ჟანრი", "average": "საშუალო მანძილით", "cosine-delta": "კოსინუს-დელტა", "yes": "კი",
    "supports": "ამყარებს", "contradicts": "ეწინააღმდეგება", "context": "კონტექსტი", "blocker": "შემაჩერებელი", "warning": "გაფრთხილება", "info": "ცნობა", "succeeded": "დასრულდა", "failed": "ვერ შესრულდა", "running": "მიმდინარეობს",
}
ORIGINS = {"A": "წყაროში წერია", "B": "გაზომილი", "C": "დასკვნა", "D": "ადამიანის ინტერპრეტაცია", "E": "ენობრივი მოდელის შეთავაზება", "F": "ადამიანის ნიშანი"}
PROBLEMS = {                           # what an import found wrong with a file, by the code of the problem
    "byte-order-mark": "ფაილი ტექნიკური ნიშნით იწყება. ის ტექსტში არ შედის.", "chapter-missing": "წიგნის სარჩევში არის თავი, რომელიც ფაილში არ დევს.",
    "chapter-repaired": "დაზიანებული მარკირება მიახლოებით წავიკითხე.", "converted-by-libreoffice": "ძველი .doc ფაილი ჯერ გარდაიქმნა და მერე წავიკითხე.",
    "empty-page": "გვერდზე ტექსტი არ არის.", "generic-xml": "უცნობი სახის XML: ტექსტი ამოღებულია, მარკირების მნიშვნელობა დაკარგულია.",
    "image-needs-ocr": "სურათს ტექსტის ფენა არ აქვს. ამოცნობა ცალკე ნაბიჯია, რომელიც ჯერ არ არსებობს.", "legacy-decoded": "ძველი ქართული შრიფტი გაიშიფრა. ფაილის კოდები ცალკე ფენად ინახება.",
    "legacy-font-unverified": "ძველი შრიფტი შეიძლება ქართულს ლათინური კოდებით მალავდეს. მისი ცხრილი შემოწმებული არ არის, ამიტომ ტექსტი არ გაიშიფრა.",
    "legacy-georgian-suspected": "ტექსტი ძველი ქართული შრიფტის კოდებს ჰგავს. პროგრამა მას თავისით არ შლის, რადგან შრიფტი ფაილში მითითებული არ არის.",
    "legacy-unmapped-character": "ძველი შრიფტის რამდენიმე ნიშანი ცხრილში არ არის და უცვლელად დარჩა.", "line-end-hyphen": "სტრიქონის ბოლოს დეფისია. ის შეიძლება სიტყვას ყოფდეს ან სიტყვის ნაწილი იყოს. უცვლელად დარჩა.",
    "markdown-escapes": "Markdown-ის დამხმარე ხაზები ტექსტიდან ამოღებულია. ფაილის კოდები ცალკე ფენად ინახება.", "mixed-script-word": "სიტყვაში ქართულ ასოებს სხვა დამწერლობის ასოები ურევია.",
    "no-text": "ფაილში ტექსტი ვერ მოიძებნა.", "not-nfc": "ტექსტი Unicode-ის NFC ფორმაში არ არის. უცვლელად დარჩა.", "ocr-output": "ტექსტი ამომცნობმა პროგრამამ შექმნა და ადამიანს არ შეუმოწმებია.",
    "record-without-text": "ჩანაწერები ტექსტის გარეშე გამოტოვებულია.", "repeated-passage": "ტექსტში დიდი მონაკვეთი ორჯერ წერია. სიხშირეები გაზრდილი იქნება, სანამ ფაილი არ გასწორდება.",
    "scanned-page": "გვერდი სურათია. მის ტექსტს ამოცნობა სჭირდება.", "symbol-font-character": "სიმბოლოების შრიფტის ნიშნები კოდებად დარჩა. მათი მნიშვნელობა შრიფტზეა დამოკიდებული.",
    "tei-apparatus-without-text": "ვარიანტების ადგილები ძირითადი წაკითხვის გარეშეა და ტექსტში აკლია. შეიტანეთ ერთი მოწმე.", "tei-element-not-interpreted": "ზოგი TEI ელემენტი უბრალო ტექსტად წავიკითხე.",
    "tei-part-not-imported": "ის ნაწილები, რომლებიც ტექსტი არ არის, წყაროს ფაილში დარჩა.", "tei-witness-silent": "აპარატი ამ ადგილებში მოწმეს არ ასახელებს. ჩავთვალე, რომ ძირითად წაკითხვას ეთანხმება.",
    "text-box-skipped": "ფაილში ტექსტის ჩარჩოებია. მათი ტექსტი არ წაკითხულა.", "tracked-changes": "ფაილში ჩანიშნული ცვლილებებია. ჩამატებული წავიკითხე, წაშლილი გამოვტოვე.",
    "unresolved-entity": "ტექსტის გარეთ განსაზღვრული ნიშნები არ წაკითხულა.", "control-character": "ტექსტში უხილავი სამართავი ნიშნებია.",
    "replacement-character": "ფაილში ასოები დაკარგულია და მათ ადგილას � წერია.", "private-use-character": "ზოგი ნიშნის მნიშვნელობა კონკრეტულ შრიფტზეა დამოკიდებული.",
}
COLUMNS = {
    "number": "№", "syllables": "მარცვლები", "rhyme": "რითმა", "rhyme_syllables": "რითმის მარცვლები", "stanzas": "სტროფები",
    "word": "სიტყვა", "count": "რაოდენობა", "per_10k": "10 000 სიტყვაზე", "parts_with_it": "რამდენ ნაწილშია", "dp": "უთანაბრობა DP", "dp_norm": "უთანაბრობა (0 თანაბარი, 1 ერთ ადგილას)", "first": "პირველად", "last": "ბოლოს", "document": "ტექსტი №", "title": "სათაური", "words": "სიტყვები", "period": "პერიოდი", "places": "ადგილები",
    "types": "სხვადასხვა სიტყვა", "hapax": "ერთხელ ნახმარი", "hapax_share": "ერთხელ ნახმარის წილი", "ttr": "მრავალფეროვნება (TTR)", "mattr": "მრავალფეროვნება (საშუალო ფანჯრებში)", "yule_k": "იულის K", "word_length": "სიტყვის სიგრძე", "sentence_length": "წინადადების სიგრძე", "phrase": "ფრაზა",
    "together": "ერთად", "node_count": "საძიებო სიტყვა", "expected": "მოსალოდნელი", "mi": "MI", "log_dice": "logDice", "log_likelihood": "ლოგ-ალბათობა", "zeta": "ზეტა", "target_per_10k": "ჯგუფში, 10 000-ზე", "comparison_per_10k": "სხვებში, 10 000-ზე", "difference": "სხვაობა", "low": "ქვედა ზღვარი", "high": "ზედა ზღვარი",
    "target_texts": "ჯგუფის ტექსტები", "comparison_texts": "შესადარებელი ტექსტები", "p": "p", "p_adjusted": "p, გასწორებული", "a": "ა", "b": "ბ", "distance": "მანძილი", "labels": "ნიშნულები", "documents": "ტექსტები", "share": "წილი", "feature": "ნიშანი", "features": "ნიშნები", "author": "ავტორი", "share_of_rounds_won": "მოგებული რაუნდების წილი",
    "nearest_distance": "უახლოესი მანძილი", "result": "შედეგი", "candidates": "კანდიდატები", "start": "დასაწყისი", "end": "დასასრული", "sign": "ნიშანი", "turn": "რეპლიკა", "level": "დონე", "verb": "თქმის ზმნა", "closed": "დახურულია", "turns": "რეპლიკები", "heading": "სათაური", "score": "ქულა", "reasons": "საფუძველი",
    "position": "ადგილი ტექსტში", "share_of_text": "ტექსტის წილი", "speech_share": "მეტყველების წილი", "longest_turn": "უგრძესი რეპლიკა", "narrator_words": "მთხრობლის სიტყვები", "time": "დროის გამოთქმა", "looking_back": "მოგონება", "looking_forward": "წინ გახედვა", "evidential": "გაგონილი", "reader": "მიმართვა მკითხველს",
    "first_person": "პირველი პირი", "second_person": "მეორე პირი", "questions": "კითხვა", "exclamations": "ძახილი", "marks": "მკითხველის ნიშნები", "cue": "ნიშანი", "what": "რა არის", "value": "მნიშვნელობა", "basis": "საფუძველი", "name": "სახელი", "acting": "მოქმედი (ერგატივში)", "near_speech_verb": "თქმის ზმნასთან", "forms": "ფორმები", "cases": "ბრუნვები",
    "hint": "მინიშნება", "character": "პერსონაჟი", "mentions": "ხსენება", "units_with": "რამდენ მონაკვეთშია", "words_spoken": "წარმოთქმული სიტყვები", "spoken_to": "მიმართვა მისდამი", "by_unit": "მონაკვეთების მიხედვით", "from": "ვისგან", "to": "ვისკენ", "pair": "წყვილი", "unit": "მონაკვეთი", "jaccard": "ჟაკარი", "degree": "კავშირები", "strength": "სიმტკიცე",
    "betweenness": "შუამავლობა", "rank": "რიგი", "groups": "ჯგუფები", "by_slice": "ნაწილების მიხედვით", "entry": "ჩანაწერი", "kind": "სახე", "different_forms": "სხვადასხვა ფორმა", "group": "ჯგუფი", "texts": "ტექსტები", "texts_with_it": "რამდენ ტექსტშია", "median_per_10k": "მედიანა, 10 000-ზე", "mean_per_10k": "საშუალო, 10 000-ზე",
    "topic": "ჯგუფი", "coherence": "შეკრულობა", "stability": "მდგრადობა", "largest_author": "ყველაზე დიდი წილის ავტორი", "largest_author_share": "მისი წილი", "remark": "შეფასება", "mean_share": "საშუალო წილი", "other_document": "მეორე ტექსტი №", "other_title": "მეორე სათაური", "other_start": "მეორის დასაწყისი", "other_end": "მეორის დასასრული",
    "likeness": "მსგავსება", "shared_words": "საერთო სიტყვები", "class": "კლასი", "same_spelling": "ერთნაირი მართლწერის წილი", "same_author": "იგივე ავტორი", "passages": "ადგილები", "longest": "უგრძესი", "classes": "კლასები", "siglum": "ნიშანი", "readings": "წაკითხვები", "agree_share": "თანხმობის წილი", "same_spelling_share": "ერთნაირი მართლწერის წილი",
    "window": "ფანჯარა, სიტყვა", "punctuation_per_10k": "პუნქტუაცია, 10 000 სიტყვაზე", "punctuation": "პუნქტუაცია", "letters": "ასოები", "clause": "შემომყვანი სიტყვები", "mean_low": "საშუალოს ქვედა ზღვარი", "mean_high": "საშუალოს ზედა ზღვარი", "rank_low": "რიგის ქვედა ზღვარი", "rank_high": "რიგის ზედა ზღვარი",
    "first_in_resamples": "პირველია ნიმუშების წილში", "units": "მონაკვეთები", "ties": "კავშირები", "density": "სიმჭიდროვე", "separate_parts": "ცალკე ნაწილები", "modularity": "მოდულარობა", "random_mean": "შემთხვევითი საშუალო", "random_at_least": "შემთხვევით ამდენივე ან მეტი (წილი)", "usable": "გამოსადეგია", "known_texts": "ცნობილი ტექსტები",
    "nearest_author_right": "უახლოესი ავტორი სწორია (წილი)", "mean_by_author": "იგივე, საშუალო ავტორებზე", "near": "ახლო ზღვარი", "far": "შორი ზღვარი", "known_named_right": "ცნობილი: სწორად დასახელდა", "known_named_wrong": "ცნობილი: შეცდომით დასახელდა", "known_undecided": "ცნობილი: გადაუწყვეტელი", "known_rejected": "ცნობილი: უარყოფილი",
    "stranger_texts": "უცხო ავტორის ცდები", "strangers_named": "უცხო: შეცდომით დასახელდა", "strangers_undecided": "უცხო: გადაუწყვეტელი", "strangers_rejected": "უცხო: სწორად უარყოფილი", "disputed_percent": "საკამათო ტექსტში, %", "candidate_percent": "კანდიდატთან, %", "others_percent": "სხვებთან, %", "gain": "დაახლოება",
    "words_before": "სიტყვები მანამდე", "signals": "ნიშნების წონა", "x": "x", "y": "y", "log_ratio": "სიხშირის შეფარდება (log2)", "shares_forms": "ფორმა სხვასაც ემთხვევა", "column": "სვეტი", "agree": "ეთანხმება ვარიანტში", "alone_together": "მხოლოდ ეს ორი ერთად", "orthographic": "მართლწერა", "morphological": "ფორმა", "absent_here": "აქ არ არის", "lexical": "სხვა სიტყვა", "order": "რიგი", "unclassified": "დაუდგენელი",
    "at": "მდებარეობა", "uncertainty": "სიზუსტე", "source": "წყარო", "nearest": "უახლოესი", "margin": "უპირატესობა", "start_word": "პირველი სიტყვა", "end_word": "ბოლო სიტყვა", "counts": "რაოდენობები", "tf_idf": "TF-IDF", "several_readings": "რამდენიმე წაკითხვა", "share_of_feature": "წილი", "person": "პირი", "other": "მეორე პირი", "may_be": "შეიძლება იყოს",
    "mean": "საშუალო", "median": "მედიანა", "sd": "გადახრა", "max": "უდიდესი",
    "witness": "მოწმე", "part": "ნაწილი", "moved_to": "გადატანილია", "form": "ფორმა", "elements": "ელემენტები",
}
TABLES = {
    "words": "სიტყვები", "distinctive": "ტექსტის გამორჩეული სიტყვები", "by_text": "ტექსტების მიხედვით", "texts": "ტექსტები", "phrases": "ფრაზები", "stanzas": "სტროფები", "kinds": "სტროფის სახეები", "rhymes": "რითმები", "collocates": "მეზობელი სიტყვები", "keywords": "დამახასიათებელი სიტყვები", "distances": "მანძილები", "stable_groups": "მდგრადი ჯგუფები", "features": "ნიშნები", "scores": "ქულები", "checks": "შემოწმება ცნობილ ტექსტებზე",
    "evidence": "დამაახლოებელი ნიშნები", "windows": "მონაკვეთები", "speech": "მეტყველება", "verbs": "თქმის ზმნები", "headings": "ტექსტის სათაურები", "proposed": "შეთავაზებული", "units": "მონაკვეთები", "cues": "საკითხავი ადგილები", "grammar": "ფორმები", "candidates": "კანდიდატები", "characters": "პერსონაჟები", "talk": "ვინ ვის ელაპარაკება",
    "open": "გაურკვეველი ხსენებები", "pairs": "წყვილები", "groups": "ჯგუფები", "over_time": "ცვლილება ტექსტის გასწვრივ", "entries": "ჩანაწერები", "by_part": "ნაწილების მიხედვით", "by_group": "ჯგუფების მიხედვით", "together": "ერთად", "with_characters": "პერსონაჟებთან ერთად", "places": "ადგილები", "topics": "სიტყვების ჯგუფები", "stretches": "სანიმუშო მონაკვეთები",
    "passages": "საერთო ადგილები", "witnesses": "მოწმეები", "classes": "კლასები", "agreement": "თანხმობა წყვილებში", "gaps": "ხარვეზები", "along": "ტექსტის გასწვრივ",
}
_WARNINGS = [(re.compile(p + r"\Z", re.S), r) for p, r in (
    (r"The texts are not on the same layer: (.*)\. Differences may come from editing", r"ტექსტების ფენები განსხვავებულია: \1. სხვაობა შეიძლება რედაქტირებიდან მოდიოდეს."),
    (r"Lemmas come from a draft analysis that no person has checked", "ლემები შავი ვარიანტია, ადამიანს არ შეუმოწმებია."),
    (r"(\S+) words have no lemma and are left out", r"\1 სიტყვას ლემა არ აქვს და არ ითვლება."),
    (r"The word does not occur here\. In a small sample that means little", "სიტყვა აქ არ გვხვდება. მცირე მასალაში ეს ბევრს არაფერს ნიშნავს."),
    (r"Texts shorter than (\S+) words have no moving average", r"\1 სიტყვაზე მოკლე ტექსტს ფანჯრებით გამოთვლილი საშუალო არ აქვს."),
    (r"The texts differ in length: compare.*", "ტექსტების სიგრძე განსხვავებულია. შეადარეთ ფანჯრებით გამოთვლილი საშუალო და არა უბრალო TTR ან ერთხელ ნახმარი სიტყვების წილი."),
    (r"(\S+) phrases are longer than the rights record allows to show", r"\1 ფრაზა უფრო გრძელია, ვიდრე უფლებების ჩანაწერი აჩვენებს."),
    (r"Syllables, word borders and letters are counted.*", "დათვლილია მარცვლები, სიტყვათა საზღვრები და ასოები. მახვილი და სიტყვის შიდა ტერფი ტექსტში არ წერია და პროგრამა არ ვარაუდობს."),
    (r"Most lines do not have 16 syllables.*", "სტრიქონების უმეტესობაში 16 მარცვალი არ არის, ამიტომ მაღალი და დაბალი შაირი აქ არაფერს ნიშნავს."),
    (r"The word occurs fewer than 20 times.*", "სიტყვა 20-ზე ნაკლებჯერ გვხვდება. ქულების ნაცვლად თვითონ ადგილები წაიკითხეთ."),
    (r"Some texts share an author.*", "ზოგი ტექსტი ერთი ავტორისაა და დამოუკიდებელი არ არის. ტესტი განსხვავებას იქაც პოულობს, სადაც ის არ არსებობს. აირჩიეთ ერთი ხმა თითო ავტორზე."),
    (r"Some authors have several texts.*", "ზოგ ავტორს რამდენიმე ტექსტი აქვს. მათ ერთად ერთი ხმა აქვთ, რადგან ერთი ავტორის ჩვევა მთელი ჯგუფის ჩვევად მოგვეჩვენებოდა."),
    (r"Texts of one author share themes.*", "ერთი ავტორის ტექსტებს საერთო თემები აქვს. სიტყვა შეიძლება თემას აჩვენებდეს და არა ჩვევას."),
    (r"The shortest text has (\S+) words\. Below (\S+) the distances are mostly noise", r"უმოკლეს ტექსტში \1 სიტყვაა. \2-ზე ნაკლებით მანძილები უმეტესად შემთხვევითია."),
    (r"The texts differ much in length\. Repeat with equal samples.*", "ტექსტების სიგრძე ძალიან განსხვავებულია. გაიმეორეთ თანაბარი ნიმუშით."),
    (r"The texts differ in (.*?)( or it is not stated for some)?: this can produce.*", r"ტექსტები განსხვავდება ამ ნიშნით: \1. ამან შეიძლება ავტორთა სხვაობის მსგავსი სურათი მოგვცეს."),
    (r"The texts differ in (\S+)", r"ტექსტები განსხვავდება ამ ნიშნით: \1."),
    (r"Document (\S+) has no author label and was left out", r"№\1 ტექსტს ავტორი არ აქვს მითითებული და გამოირიცხა."),
    (r"Document (\S+) has fewer than (\S+) words and was left out", r"№\1 ტექსტში \2-ზე ნაკლები სიტყვაა და გამოირიცხა."),
    (r"With (\S+) known texts an error rate.*", r"\1 ცნობილი ტექსტით 5-პროცენტიანი შეცდომის დონეს ვერ დავადგენთ."),
    (r"(\d+) verse or old texts under (\d+) words.*", r"\1 ლექსი ან ძველი ტექსტი \2 სიტყვაზე მოკლეა. შემოწმებისას ასეთი მონაკვეთების ნახევარი ზოგჯერ სხვა ავტორთან უფრო ახლოს იდგა."),
    (r"Fewer than five authors.*", "ხუთ ავტორზე ნაკლებია. უცხო ავტორი ადვილად დაემსგავსება რომელიმეს."),
    (r"Genre, period and edition of the disputed text are not known.*", "საკამათო ტექსტის ჟანრი, პერიოდი და გამოცემა პროგრამამ არ იცის. თვითონ შეადარეთ."),
    (r"The error rate on known texts could not be measured", "ცნობილ ტექსტებზე შეცდომის დონე ვერ გაიზომა."),
    (r"Nobody has registered these texts as witnesses.*", "ეს ტექსტები ერთი ნაწარმოების მოწმეებად არავის დაურეგისტრირებია."),
    (r"Stretches without common words were left without comparison: (.*)", "საერთო სიტყვების გარეშე დარჩენილი მონაკვეთები არ შედარებულა."),
    (r"Less than a third of the shorter text agrees: (.*)\. They may be.*", r"მოკლე ტექსტის მესამედზე ნაკლები ემთხვევა: \1. შეიძლება სხვადასხვა ტექსტი ან რედაქცია იყოს."),
    (r"A word of the list is a trace.*", "სიის სიტყვა კვალია და არა თვითონ თემა. წაიკითხეთ ადგილები. თემა ამ სიტყვების გარეშეც შეიძლება იყოს."),
    (r"Not found at all: (.*)\. Check the list.*", r"საერთოდ არ მოიძებნა: \1. დასკვნამდე სია შეამოწმეთ."),
    (r"The p-values are not corrected for the number of pairs.*", "p წყვილების რაოდენობაზე არ არის გასწორებული. 20 წყვილიდან ერთი შემთხვევითაც ჩამოვა 0,05-ს ქვემოთ."),
    (r"The texts are of different periods\..*", "ტექსტები სხვადასხვა პერიოდისაა. იმავე სიტყვას შეიძლება სხვა მნიშვნელობა ჰქონდა, ჟანრებიც განსხვავდება."),
    (r"A topic is a list of words.*", "ჯგუფი ერთმანეთთან მდგარი სიტყვების სიაა და არა თემა. სახელი მხოლოდ მონაკვეთების წაკითხვის შემდეგ დაარქვით."),
    (r"(\S+) of (\S+) topics are weak or belong mostly to one author", r"\2 ჯგუფიდან \1 სუსტია ან ძირითადად ერთ ავტორს ეკუთვნის."),
    (r"Another number of topics gives other topics.*", "ჯგუფების სხვა რაოდენობა სხვა ჯგუფებს მოგვცემს. სცადეთ რამდენიმე და დაიტოვეთ ის, რაც ბრუნდება."),
    (r"Texts of different periods in one model.*", "ერთ მოდელში სხვადასხვა პერიოდის ტექსტებია. ჯგუფი შეიძლება საუკუნის მართლწერას აჩვენებდეს."),
    (r"Likeness of vocabulary is not likeness of meaning.*", "ლექსიკის მსგავსება მნიშვნელობის მსგავსება არ არის და არც იმას ნიშნავს, რომ ერთი ტექსტი მეორეს იცნობდა."),
    (r"Period, genre and names raise it.*", "მსგავსებას პერიოდი, ჟანრი და სახელებიც ზრდის. შეადარეთ ამ ტექსტების ჩვეულებრივ მაჩვენებელს."),
    (r"The classes describe how alike the wording is.*", "კლასი აღწერს, რამდენად ჰგავს სიტყვები ერთმანეთს. ვინ ვისგან აიღო, აქედან არ ჩანს: წყარო შეიძლება მესამე ტექსტი, ბიბლია ან ჟანრის გამოთქმა იყოს."),
    (r"Free retelling, translation.*", "თავისუფალი გადმოცემა, თარგმანი და საერთო მოტივი საერთო სიტყვების გარეშე არ მოიძებნება."),
    (r"(\S+) weaker passages are not listed.*", r"\1 უფრო სუსტი ადგილი სიაში არ არის. საჭიროებისას გაზარდეთ სიის ზომა."),
    (r"Only speech with a written sign is found.*", "მოიძებნება მხოლოდ ნიშნიანი მეტყველება. ბრჭყალი და ტირე ხშირად რედაქტორის დასმულია."),
    (r"(\S+) of (\S+) passages have an opening mark without a closing one and end with their paragraph(7|\. Speeches run.*)?", r"\2 ადგილიდან \1 გახსნილია და აღარ დახურულა, ამიტომ აბზაცთან ერთად მთავრდება. ასეთი ბევრი თუ არის, დათვლილი ნამდვილზე ნაკლებია."),
    (r"(\S+) passage\(s\) have an opening mark.*", r"\1 ადგილი გახსნილია და აღარ დახურულა, ამიტომ აბზაცთან ერთად მთავრდება."),
    (r"The comparison shows that witnesses differ.*", "შედარება მხოლოდ სხვაობას აჩვენებს. რომელი წაკითხვაა უფრო ძველი, ან რა არის გამოტოვება, დამატება თუ შეცდომა, ადამიანმა უნდა გადაწყვიტოს."),
    (r"Agreement of witnesses is not descent.*", "მოწმეთა თანხმობა წარმომავლობას არ ნიშნავს. საერთო წაკითხვა შეიძლება დამოუკიდებლად გაჩენილიყო ან თავდაპირველი იყოს."),
    (r"A list to choose from.*", "ეს ასარჩევი სიაა: შეიძლება შეიცავდეს ჩვეულებრივ სიტყვებს, ხალხებსა და ადგილებს, და გამორჩეს პირი, რომელიც ერგატივში არასოდეს დგას."),
    (r"No signs of speech were found.*", "მეტყველების ნიშანი არ მოიძებნა. ეს არ ნიშნავს, რომ არავინ ლაპარაკობს."),
    (r"Speech found by the particle.*", "ნაწილაკით -ო ნაპოვნი მეტყველება არასანდოა: დასაწყისი წინა ორწერტილიდან არის აღებული."),
    (r"Proposed borders are a guess.*", "შეთავაზებული საზღვრები ვარაუდია: 47 ნაწარმოებზე დაახლოებით ყოველი მესამე დაემთხვა ტექსტის თავს."),
    (r"Cues are places to read.*", "ეს საკითხავი ადგილებია და არა დასკვნები. მოგონების სიტყვა ანალეფსისს არ ამტკიცებს."),
    (r"Counts of cues are for units of different length.*", "მონაკვეთების სიგრძე განსხვავებულია. შედარებამდე რაოდენობა მთხრობლის სიტყვებზე გაყავით. დიაგრამაზე ეს უკვე გაკეთებულია."),
    (r"The units are equal pieces.*", "მონაკვეთები პროგრამის დაყოფილი თანაბარი ნაჭრებია და არა კომპოზიციის ნაწილები."),
    (r"Levels, perspective, order and tempo.*", "თხრობის დონეს, ხედვის წერტილს, დროის რიგსა და ტემპს მკითხველი ნიშნავს."),
    (r"This is a partial analysis: (\S+) of (\S+) words have no reading.*", r"ანალიზი ნაწილობრივია: \2 სიტყვიდან \1 წაკითხული არ არის, და ეს სიტყვები შემთხვევითი ნიმუში არ არის."),
    (r"The readings are a draft.*", "გრამატიკული წაკითხვები შავი ვარიანტია, ბოლომდე არავის შეუმოწმებია."),
    (r"Without a comparison corpus.*", "შესადარებელი კორპუსის გარეშე რიგი მხოლოდ ბრუნვის ნიშნებსა და თქმის ზმნებს ეყრდნობა."),
    (r"Only names and titles of the register.*", "ითვლება მხოლოდ სიაში შეტანილი სახელები და წოდებები. ნაცვალსახელები და გამოტოვებული ქვემდებარე არ ითვლება, რადგან ქართულისთვის შემოწმებული საშუალება ვერ ვიპოვეთ."),
    (r"The number of mentions is not importance.*", "ხსენების რაოდენობა მნიშვნელობას ან ძალაუფლებას არ ნიშნავს."),
    (r"The speaker is named beside (\S+) of (\S+) turns.*", r"\2 რეპლიკიდან მოსაუბრე დასახელებულია \1-თან. დანარჩენები არავისთვის მიგვიწერია."),
    (r"Read every passage before it goes.*", "ყოველი ადგილი წაიკითხეთ, სანამ სიაში შეიტანთ: სახელი შეიძლება სხვა წინადადებას ეკუთვნოდეს."),
    (r"Standing in one unit is not friendship.*", "ერთ მონაკვეთში ყოფნა მეგობრობას, საუბარს ან კავშირს არ ნიშნავს. ურთიერთობის სახე მხოლოდ მკითხველის ჩანაწერიდან მოდის, ტექსტის ადგილთან ერთად."),
    (r"With (\S+) characters a table says more.*", r"პერსონაჟი სულ \1 არის. ცხრილი აქ ნახაზსა და საზომებზე მეტს ამბობს."),
    (r"Only one definition of 'together'.*", "სიტყვა „ერთად“ მხოლოდ ერთი განსაზღვრებით შემოწმდა. სცადეთ მეორეც."),
    (r"The groups are no clearer.*", "ჯგუფები შემთხვევითზე მკაფიო არ არის. ნუ განმარტავთ."),
    (r"Groups of (\S+) and (\S+) texts are described and not tested.*", r"\1 და \2 ტექსტის ჯგუფები აღწერილია და არა შემოწმებული: ტექსტი ცოტაა."),
    (r"Fewer than ten texts in a group.*", "ჯგუფში ათზე ნაკლები ტექსტია. p-ს სიფრთხილით მოეკიდეთ."),
)]


def warning(text: str) -> str:
    """The Georgian wording, or the original where there is none."""
    for p, r in _WARNINGS:
        if m := p.match(text):
            return r(m) if callable(r) else m.expand(r)
    return text


def value(v) -> str:
    return VALUES.get(v, v) if isinstance(v, str) else v


FACTS = {
    "words": "სიტყვები", "different_words": "სხვადასხვა სიტყვა", "word": "სიტყვა", "count": "რაოდენობა", "per_10k": "ყოველ 10 000 სიტყვაზე", "found": "ნაპოვნია", "texts": "ტექსტები", "turns": "რეპლიკები", "words_in_speech": "სიტყვები მეტყველებაში", "share_of_words": "მეტყველების წილი",
    "turns_without_speaker": "რეპლიკები დაუსახელებელი მოსაუბრით", "open_mentions": "გაურკვეველი ხსენებები", "characters": "პერსონაჟები", "paragraphs": "აბზაცები", "usual": "ჩვეულებრივი მსგავსება", "top_hundredth": "ყველაზე მსგავსი მეასედის ზღვარი", "distance": "მანძილის საზომი", "agreement_p": "p, ავტორთა ჯგუფებთან თანხმობისა",
    "features_used": "გამოყენებული ნიშნები", "explained_by_two_axes": "რუკაზე დატეული სხვაობის წილი", "agreement_with_author_groups": "თანხმობა ავტორთა ჯგუფებთან", "span": "მანძილი სიტყვებში", "node_count": "სიტყვის ხმარებები", "target": "ჯგუფი", "correction": "p-ს გასწორება", "target_texts": "ჯგუფის ტექსტები", "words_tested": "შემოწმებული სიტყვები",
    "comparison_texts": "შესადარებელი ტექსტები", "passages": "საერთო ადგილები", "limit_of_score": "ქულის ზღვარი", "as_good_in_shuffled_texts": "ასეთივე კარგი არეულ ტექსტებში", "places": "შედარებული ადგილები", "beyond_spelling": "სხვაობა მართლწერის გარდა", "places_with_variants": "ადგილები სხვაობით", "stretches": "მონაკვეთები",
    "usable_words": "გამოყენებული სიტყვები", "chance_coherence": "შემთხვევითი შეკრულობა", "order_agreement": "რიგის თანხმობა ორ განსაზღვრებას შორის", "known_windows": "ცნობილი ტექსტების მონაკვეთები", "known_windows_right": "მათგან სწორად მიკუთვნებული", "words_without_reading": "წაუკითხავი სიტყვები", "words_with_several_readings": "სიტყვები რამდენიმე წაკითხვით",
    "checked_by_a_person": "ადამიანის შემოწმებული", "count_of_units": "მონაკვეთები", "window": "ფანჯარა, სიტყვა", "list": "სიტყვების სია №", "register_run": "პერსონაჟთა სია №",
}


def outcome(f: dict) -> str:
    """The result of an attribution in the only wording that is allowed."""
    if f["outcome"] == "consistent":
        return f"გაანალიზებული ნიშნები უფრო შეთავსებადია იმ საყრდენ ტექსტებთან, რომლებიც ამ ავტორს უკავშირდება: {', '.join(f['candidates'])}. ეს ითქმის მხოლოდ არჩეულ მოდელზე და ამ კორპუსზე და ავტორობას არ ამტკიცებს."
    if f["outcome"] == "inconsistent":
        return "გაანალიზებული ნიშნები ამ კორპუსის არც ერთ ავტორს არ ერგება არჩეული მოდელით. შეიძლება ავტორი სიაში არ არის."
    return "ეს მასალა და ეს მოდელი საკითხს ვერ წყვეტს."


def facts(f: dict) -> list[tuple[str, object]]:
    """The single numbers of a run. Lists and trees stay in the tables and pictures."""
    return ([("დასკვნა", outcome(f))] if "outcome" in f else []) + [(FACTS[k], value(v)) for k, v in f.items() if k in FACTS and isinstance(v, (int, float, str)) and not isinstance(v, bool)]


_REFUSALS = [(re.compile(p + r"\Z", re.S), r) for p, r in (
    (r"Name one story or one or more views: .*", "დაასახელეთ ერთი ამბავი ან ერთი თუ მეტი ხედი."),
    (r"The form '(\w+)' cannot show run (\d+) of '.*'", r"ეს ხედი №\2 ანალიზს ვერ აჩვენებს."),
    (r"Run (\d+) has no .*, which the form '.*' needs", r"№\1 ანალიზს ამ ხედისთვის საჭირო მონაცემები არ აქვს."),
    (r"The form '.*' cannot be drawn from these settings of the analysis", "ამ პარამეტრებით გაშვებული ანალიზიდან ეს ხედი არ იხაზება. აირჩიეთ სხვა ხედი."),
    (r"The form '.*' has no control (.*)\. Known: (.*)", r"ამ ხედს ასეთი არჩევანი არ აქვს: \1. აქვს: \2."),
    (r"The form '.*' cannot follow the scroll\. Known: (.*)", r"ეს ხედი გადახვევას ვერ მიჰყვება. შეუძლია: \1."),
    (r"There is no form '(.*)'\. Known: (.*)", r"ხედი „\1“ არ არსებობს. არის: \2."),
    (r"The control '(\w+)' takes a number from (\S+) to (\S+)", r"\1: რიცხვი \2-დან \3-მდე."),
    (r"The control '(\w+)' takes (?:a list|one value)", r"\1: მნიშვნელობის სახე არასწორია."),
    (r"The data have no (.*)", r"მონაცემებში არ არის: \1."),
    (r"Name each run once", "ყოველი ანალიზი ერთხელ დაასახელეთ."),
    (r"The results of run (\d+) have no form to explore yet", r"№\1 ანალიზის შედეგს ხედი ჯერ არ აქვს."),
    (r"These runs answer different questions and cannot stand in one picture", "ეს ანალიზები სხვადასხვა კითხვას პასუხობს და ერთ სურათში ვერ დადგება."),
    (r"This picture takes at most (\d+) run\(s\)", r"ამ სურათში მეტი არ ეტევა: \1 ანალიზი."),
    (r"These runs counted different texts\. Compare only runs over the same corpus", "ეს ანალიზები სხვადასხვა ტექსტებზეა დათვლილი. შეადარეთ მხოლოდ ერთი კორპუსის შედეგები."),
    (r"Two of these runs count the same word", "ორი ანალიზი ერთსა და იმავე სიტყვას ითვლის."),
    (r"Run (\d+) found no shared passages, so there is nothing to draw", r"№\1 ანალიზმა საერთო ადგილი ვერ იპოვა, ამიტომ დასახატი არაფერია."),
    (r"There is no saved view (\d+)", r"შენახული ხედი №\1 არ არსებობს."),
    (r"There is no saved story (\d+)", r"ამბავი №\1 არ არსებობს."),
    (r"There is no saved version (\d+)", r"შენახული ვერსია №\1 არ არსებობს."),
    (r"Version (\d+) was already changed: the newer one is (\d+)", r"№\1 უკვე შეცვლილია, ახალი ვერსიაა №\2."),
    (r"Ask for at most 400 passages at a time", "ერთ ჯერზე 400 ადგილზე მეტი არ იხსნება."),
    (r"These colours cannot be seen on a light page: (.*)", r"ეს ფერები ღია გვერდზე ცუდად ჩანს: \1."),
    (r"One name stands in two groups", "ერთი სახელი ორ ჯგუფშია."),
    (r"The ground of a story must be light", "ამბის ფონი ღია უნდა იყოს."),
    (r"The ground of a story is not beige or cream", "ამბის ფონი კრემისფერი ან ჩალისფერი არ უნდა იყოს."),
    (r"A section of text has no view, and every other section needs one", "ტექსტის მონაკვეთს ხედი არ სჭირდება, დანარჩენებს კი სჭირდება."),
    (r"Sections 'steps', 'across' and 'pair' need steps, and the others take none", "ნაბიჯები მხოლოდ steps, across და pair მონაკვეთებს აქვს."),
    (r"A comparison takes two or three pictures", "შედარებას ორი ან სამი სურათი სჭირდება."),
    (r"A comparison takes two pictures", "შედარებაში ორი სურათია."),
    (r"An opening with a picture or a passage needs a view, and a poster takes none", "სურათით ან პასაჟით დაწყებას ხედი სჭირდება, სათაურით დაწყებას არა."),
    (r"Every section is hidden", "ყველა მონაკვეთი დამალულია. ერთი მაინც უნდა ჩანდეს."),
    (r"Results on style compare whole texts, so there is no passage to open with", "სტილის ანალიზი მთელ ტექსტებს ადარებს, ამიტომ დასაწყისად პასაჟი არ აქვს."),
    (r"There is no fact (.*)", r"ფაქტი არ არსებობს: \1."),
    (r"No cited fact holds the number (.*)", r"მითითებულ ფაქტებში ეს რიცხვი არ არის: \1."),
    (r"No text of these analyses holds the quotation (.*)", r"ეს ციტატა ამ ანალიზების ტექსტებში ვერ მოიძებნა: \1."),
    (r"The proposal names runs outside its brief", "მონახაზი სხვა ანალიზს ასახელებს, რომელიც მისთვის არ მიგიციათ."),
    (r"The proposal is not JSON: line (\d+)", r"მონახაზი JSON არ არის, შეცდომა \1-ე სტრიქონშია."),
    (r"Say who wrote the proposal.*", "ჩაწერეთ, რომელმა მოდელმა დაწერა მონახაზი."),
    (r"There is no proposal (\d+)", r"მონახაზი №\1 არ არსებობს."),
    (r"Decide about every section of the proposal first", "ჯერ ყოველ მონაკვეთზე გადაწყვიტეთ: მიღება თუ უარყოფა."),
    (r"The sections of the story and the decisions do not agree", "ამბის მონაკვეთები და თქვენი გადაწყვეტილებები ერთმანეთს არ ემთხვევა."),
    (r"Section (\d+) of the proposal has a fault and was not changed: (.*)", lambda m: f"{m[1]}-ე მონაკვეთს ხარვეზი აქვს და არ შეცვლილა: {refusal(m[2])}"),
    (r"The beginning of the proposal has a fault and was not changed: (.*)", lambda m: f"შესავალს ან დასკვნას ხარვეზი აქვს და არ შეცვლილა: {refusal(m[1])}"),
    (r"A story that grew out of a proposal is saved from the review.*", "მონახაზიდან მიღებული ამბავი მონახაზის შემოწმების გვერდიდან ინახება."),
    (r"A sideways section needs at least three panels.*", "გვერდზე წასაკითხ მონაკვეთს სამი სურათი მაინც სჭირდება."),
    (r"This section is empty", "მონაკვეთი ცარიელია."),
    (r"There is nothing to show: name a view", "დაასახელეთ ხედი."),
    (r"No stanzas were found.*", "სტროფები ვერ მოიძებნა: ტექსტში ორი ან მეტი სტრიქონის ბლოკი არ არის."),
    (r"The rights record does not allow the export of derived data for document\(s\) (.*)", r"უფლებების ჩანაწერი ამ ტექსტების მონაცემთა გაცემას არ უშვებს: №\1."),
    (r"The rights record does not allow numbers from document\(s\) (.*) to leave the program.*", r"უფლებების ჩანაწერი ამ ტექსტების მონაცემთა გაცემას არ უშვებს: №\1. მხოლოდ თქვენთვის რომ შეინახოთ, მონიშნეთ „პირადი ეგზემპლარი“."),
    (r"The rights record of document (\S+) does not allow.*", r"№\1 ტექსტის უფლებების ჩანაწერი ამას არ უშვებს."),
    (r"Say which word.*", "ჩაწერეთ სიტყვა."),
    (r"This analysis takes one text at a time", "ეს ანალიზი ერთ ტექსტს იღებს."),
    (r"At least two texts are needed", "საჭიროა ორი ტექსტი მაინც."),
    (r"Name two or more different texts that are witnesses of one work", "აირჩიეთ ერთი ნაწარმოების ორი ან მეტი ტექსტი."),
    (r"Give either documents or a corpus", "აირჩიეთ ტექსტები ან კორპუსი."),
    (r"Document (\S+) has no lemmas.*", r"№\1 ტექსტს წაკითხვები არ აქვს. ჯერ გაუშვით: gtrdh annotate \1."),
    (r"There is no such register of characters for document (\d+).*", r"№\1 ტექსტს პერსონაჟთა სია ჯერ არ აქვს. შეადგინეთ ის განყოფილებაში „პერსონაჟები“."),
    (r"There is no such list of themes.*", "თემების სიტყვების სია ჯერ არ არის. შეადგინეთ ის ამავე გვერდზე."),
    (r"Version (\S+) of '(.*)' can still change.*", r"კორპუსი „\2“ ჯერ ღიაა. ანალიზამდე გაყინეთ."),
    (r"Version (\S+) of '(.*)' is frozen.*", r"კორპუსი „\2“ გაყინულია და აღარ იცვლება."),
    (r"There is already a corpus '(.*)'", r"კორპუსი „\1“ უკვე არსებობს."),
    (r"An empty corpus cannot be frozen", "ცარიელი კორპუსი ვერ გაიყინება."),
    (r"Name the disputed text.*|Name the text to go through.*|Name the text whose names you look for.*", "აირჩიეთ შესამოწმებელი ტექსტი."),
    (r"The disputed text is part of the comparison corpus", "შესამოწმებელი ტექსტი შესადარებელ კორპუსშია. აირჩიეთ სხვა კორპუსი ან ტექსტი."),
    (r"The disputed text has (\S+) words\. Under (\S+).*", r"შესამოწმებელ ტექსტში \1 სიტყვაა. \2-ზე ნაკლებით ავტორობის შედარება არ კეთდება."),
    (r"Too few comparison texts.*", "შესადარებელი ტექსტი ცოტაა: საჭიროა სულ მცირე ორი ავტორი ორ-ორი ნაწარმოებით და მესამე საკონტროლოდ."),
    (r"Fewer than two characters have (\S+) mentions.*", r"\1-ჯერ ხსენებული ორი პერსონაჟი მაინც არ არის. შეამცირეთ ზღვარი ან შეავსეთ სია."),
    (r"'(.*)' was not consulted.*", r"„\1“ წაკითხული არ არის, ამიტომ მისი ციტირება არ შეიძლება."),
    (r"'(.*)' is not in the bibliography.*", r"„\1“ ბიბლიოგრაფიაში არ არის."),
    (r"a value needs a source.*", "მიუთითეთ წყარო: სად წაიკითხეთ ეს."),
    (r"a title is needed.*", "სათაური აუცილებელია. უსათაურო ტექსტს სამუშაო სათაური მიეცით."),
    (r"A report needs a \S+", "ანგარიშს სათაური და საკვლევი კითხვა სჭირდება."),
    (r"Name documents or runs.*", "აირჩიეთ ტექსტი ან შედეგი."),
    (r"There is no document (\S+)", r"№\1 ტექსტი არ არსებობს."),
    (r"Run (\S+) has no table", r"№\1 შედეგს ცხრილი არ აქვს."),
    (r"This kind of file cannot be read: (\S+).*", r"ასეთი ფაილი არ იკითხება: \1."),
    (r"Rights must allow storing.*|The rights record does not allow storing.*", "შენახვის უფლება არ არის მონიშნული."),
    (r"PDF needs LibreOffice.*", "PDF-ისთვის LibreOffice არის საჭირო. შეინახეთ HTML და ბრაუზერიდან დაბეჭდეთ PDF-ად."),
    (r"Markdown keeps its pictures.*", "Markdown ცალკე საქაღალდეს ქმნის დიაგრამებისთვის, ამიტომ ბრძანებით იწერება: gtrdh report write."),
    (r"This passage is already link (\d+)", r"ეს ადგილი უკვე შენახულია: კავშირი №\1."),
    (r"Who took from whom needs a reason.*", "ვინ ვისგან აიღო, ამას დასაბუთება სჭირდება. დაწერეთ შენიშვნა."),
    (r"The sheet is empty", "ფორმა ცარიელია."),
    (r"Say who (?:does this|imports the file).*", "პროგრამამ არ იცის, ვინ მუშაობს. გაუშვით ასე: gtrdh app --by სახელი."),
    (r"The decision is confirmed, rejected or revised", "გადაწყვეტილება არის დადასტურება, უარყოფა ან გადასინჯვა."),
    (r"(?:The file does not hold|The list has no|The file has no|The register has no) .*", "ფორმა შეუვსებელია ან სხვა სახისაა."),
    (r"There is no (?:run|result) (\S+)", r"№\1 შედეგი არ არსებობს."),
    (r"There is no (?:claim) (\S+)", r"№\1 მტკიცება არ არსებობს."),
    (r"There is no (?:relation) (\S+)", r"№\1 ურთიერთობა არ არსებობს."),
    (r"There is no (?:link) (\S+)", r"№\1 კავშირი არ არსებობს."),
    (r"There is no set of marks (\S+)", r"№\1 ნიშნები არ არსებობს."),
    (r"There is no corpus '(.*)'", r"კორპუსი „\1“ არ არსებობს."),
    (r"There is no analysis '(.*)'", r"ანალიზი „\1“ არ არსებობს."),
    (r"Version \S+ of '(.*)' is still open", r"კორპუსი „\1“ ჯერ ისევ ღიაა."),
    (r"Version \S+ of '(.*)' is already frozen", r"კორპუსი „\1“ უკვე გაყინულია."),
    (r"Run (\S+) is not a finished.*", r"№\1 ანალიზი არ დასრულებულა."),
    (r"Run (\S+) used version (\S+) of the method.*", r"№\1 ანალიზი მეთოდის \2 ვერსიით შესრულდა, პროგრამაში კი სხვა ვერსიაა. თავიდან გაუშვით და არა გაიმეორეთ."),
    (r"Run (\S+) cannot leave as '(.*)'", r"№\1 შედეგი \2 ფაილად არ ინახება."),
    (r"Run (\S+) has passages 1 to (\S+)", r"№\1 შედეგში \2 ადგილია."),
    (r"Run (\S+) has no result '(.*)'", r"№\1 შედეგში „\2“ არ არის."),
    (r"The text has pages 1 to (\S+)", r"ტექსტს \1 გვერდი აქვს."),
    (r"Choose a place between 0 and (\S+)", r"ადგილი 0-დან \1-მდე უნდა იყოს."),
    (r"There is no word at this place", "ამ ადგილას სიტყვა არ დგას."),
    (r"The (?:request|file) is larger than the limit.*", "ფაილი დასაშვებზე დიდია."),
    (r"period is one of.*", "აირჩიეთ ენის პერიოდი."),
    (r"A corpus needs a name.*", "კორპუსს სჭირდება სახელი, მიზანი და ცნობა, საიდან აირჩა ტექსტები."),
    (r"Name one document.*", "აირჩიეთ ერთი ტექსტი."),
    (r"Document (\S+) has (\S+) divisions", r"№\1 ტექსტს მხოლოდ \2 ნაწილი აქვს."),
    (r"Document (\S+) has fewer than (\S+) words", r"№\1 ტექსტში \2 სიტყვაზე ნაკლებია."),
    (r"Document (\S+) is not divided into words yet.*", r"№\1 ტექსტი ბაზაში არ არის ან სიტყვებად ჯერ არ დაყოფილა."),
    (r"Two of these texts have the same sign.*", "ორ ტექსტს ერთი და იგივე ნიშანი აქვს: ისინი სხვადასხვა ნაწარმოებს ეკუთვნის."),
    (r"A register of characters belongs to one text.*", "პერსონაჟთა სია ერთ ტექსტს ეკუთვნის. აირჩიეთ ერთი ტექსტი."),
    (r"The set (\S+) belongs to another text or layer", r"№\1 ნიშნები სხვა ტექსტს ან ფენას ეკუთვნის."),
    (r"Unknown setting: (.*)\. Known.*", r"უცნობი პარამეტრი: \1."),
    (r"(\S+) must be (?:true or false|a number|7), not '(.*)'", r"პარამეტრი \1 რიცხვი უნდა იყოს. „\2“ არ გამოდგება."),
    (r"'(\S+)' does not take a disputed text", "ამ ანალიზს შესამოწმებელი ტექსტი არ სჭირდება."),
    (r"There are no words to count", "დასათვლელი სიტყვა არ არის."),
    (r"No text has (.*)=(.*), or all have\. Values here: (.*)", r"ჯგუფი „\2“ არ გამოიყო: ან არცერთ ტექსტს აქვს, ან ყველას. აქ არის: \3."),
    (r"Write features as.*", "ნიშნები ასე იწერება: words:1:300 (300 ხშირი სიტყვა) ან characters:3:1000 (სამ-სამი ასო, 1000 ხშირი)."),
    (r"Unknown distance '(.*)'\. Use one of: (.*)", r"მანძილი „\1“ არ არსებობს. აირჩიეთ: \2."),
    (r"At least three texts are needed.*", "საჭიროა სამი ტექსტი მაინც: მანძილს აზრი მხოლოდ სხვა მანძილის გვერდით აქვს."),
    (r"Texts of at least two authors are needed.*", "საჭიროა ორი ავტორის ტექსტები მაინც."),
    (r"The text has (\S+) words, fewer than two windows of (\S+)", r"ტექსტში \1 სიტყვაა, ეს \2-სიტყვიან ორ ფანჯარაზე ნაკლებია."),
    (r"(\S+) stretches with (\S+) usable words are too few.*", r"\1 მონაკვეთი და \2 გამოსადეგი სიტყვა ამდენი ჯგუფისთვის ცოტაა. შეამცირეთ ჯგუფების რიცხვი ან დაამატეთ ტექსტები."),
    (r"The texts are too short", "ტექსტები ძალიან მოკლეა."),
    (r"An empty quotation names no place", "ციტატა ცარიელია."),
    (r"'(.*)' is not found in the text layer that is used", r"„\1“ ამ ტექსტში ვერ მოიძებნა. ციტატა ზუსტად უნდა ემთხვეოდეს."),
    (r"'(.*)' occurs (\S+) times\. Quote more.*", r"„\1“ \2-ჯერ გვხვდება. მოიყვანეთ მეტი სიტყვა ან დაამატეთ nth: 1, 2, ..."),
    (r"'(.*)' occurs (\S+) times, so nth: (\S+) does not exist", r"„\1“ \2-ჯერ გვხვდება, ამიტომ nth: \3 არ არსებობს."),
    (r"Name the place.*", "მიუთითეთ ადგილი: from (ციტატა) ან start (რიცხვი)."),
    (r"Positions (\S+) to (\S+) are not a passage.*", r"\1-დან \2-მდე ამ ტექსტში მონაკვეთი არ არის."),
    (r"A passage needs an end", "მონაკვეთს დასასრული სჭირდება."),
    (r"For the words of a model give ai.*", "ენობრივი მოდელის სიტყვებს ველი ai სჭირდება: model, provider, external და prompt."),
    (r"Say where in '(.*)': locator", r"მიუთითეთ ადგილი წყაროში „\1“: locator."),
    (r"Evidence is a passage.*", "საბუთი არის ტექსტის ადგილი, შედეგი ან წაკითხული წყარო."),
    (r"The claim has no statement", "ჩაწერეთ თვითონ მტკიცება (statement)."),
    (r"kind is one of (.*); category is one of (.*)", r"kind უნდა იყოს: \1. category უნდა იყოს: \2."),
    (r"A claim needs (\S+): .*", r"მტკიცებას აკლია ველი \1."),
    (r"stance is supports, contradicts or context", "stance არის supports, contradicts ან context."),
    (r"'from' is later than 'to'", "დასაწყისი დასასრულზე გვიანია."),
    (r"status '.*' needs a value", "ჩაწერეთ ცნობა."),
    (r"status '.*' cannot carry a value", "უცნობ ველს ცნობა არ ეწერება."),
    (r"a disputed field needs.*", "სადავო ველს ორი ცნობა მაინც სჭირდება."),
    (r"an uncertain value is.*|certainty '.*' does not fit.*", "სანდოობა არჩეულ მდგომარეობას არ შეეფერება."),
    (r"unknown metadata fields: (.*)", r"უცნობი ველები: \1."),
    (r"unknown fields: (.*)\. Known.*", r"უცნობი ველები: \1."),
    (r"length is short or detailed", "აირჩიეთ მოკლე ან სრული ანგარიში."),
    (r"Give either a record.*", "ახალ ტექსტს აღწერა სჭირდება."),
    (r"This file was already imported as document (\S+)", r"ეს ფაილი უკვე ბაზაშია: №\1."),
    (r"The file changed while.*", "ფაილი შეტანის დროს შეიცვალა. სცადეთ თავიდან."),
    (r"The file is empty", "ფაილი ცარიელია."),
    (r"No reader for '(.*)' files.*", r"\1 ფაილი არ იკითხება."),
    (r"The name says (\S+), the content is (.*)\. Rename.*", r"ფაილს \1 ჰქვია, შიგნით კი სხვა რამ არის (\2). თუ შიგთავსი სწორია, შეუცვალეთ სახელი."),
    (r"Only Markdown and TEI files.*", "ნაწილის არჩევა მხოლოდ Markdown და TEI ფაილში შეიძლება."),
    (r"The text contains NUL characters.*", "ეს, როგორც ჩანს, ტექსტური ფაილი არ არის."),
    (r"A character needs a name.*", "ყოველ პერსონაჟს სახელი სჭირდება, ველები კი ფორმის მიხედვით უნდა დარჩეს."),
    (r"'(.*)' stands twice.*", r"„\1“ ორჯერ წერია. ორ სეხნიას განსხვავებული სახელი მიეცით."),
    (r"A relation has unknown fields: (.*)", r"ურთიერთობაში უცნობი ველებია: \1."),
    (r"'(.*)' is not among the characters", r"„\1“ პერსონაჟთა სიაში არ არის."),
    (r"'(.*)' is not a kind of relation\. Kinds: (.*)", r"„\1“ ურთიერთობის სახე არ არის. აირჩიეთ: \2."),
    (r"The relation (.*) has no passage.*", r"ურთიერთობას (\1) ადგილი აკლია. მოიყვანეთ სიტყვები, სადაც ეს წერია."),
    (r"certainty is certain, probable, possible or disputed", "certainty არის certain, probable, possible ან disputed."),
    (r"Unknown scheme '(.*)'\. Use one of: (.*)", r"სქემა „\1“ არ არსებობს. აირჩიეთ: \2."),
    (r"Say in 'guideline' by which rule.*", "ველში guideline დაწერეთ, რა წესით დაყავით ტექსტი. უამისოდ ვერავინ გაიმეორებს."),
    (r"Mark (\S+) has unknown fields: (.*)", r"\1-ე ნიშანში უცნობი ველებია: \2."),
    (r"Mark (\S+): '(.*)' is not a label of '(.*)'\. Labels: (.*)", r"\1-ე ნიშანი: „\2“ სქემაში არ არის. აირჩიეთ: \4."),
    (r"Only sets of one scheme.*", "შედარება მხოლოდ ერთი სქემის ნიშნებს შორის შეიძლება."),
    (r"Say in 'guideline' how the words were chosen.*", "ველში guideline დაწერეთ, როგორ და რომელი პერიოდიდან შეარჩიეთ სიტყვები. ახალი ცნება ძველ ტექსტში შეიძლება არც იყოს."),
    (r"'(.*)' has unknown fields: (.*)", r"„\1“: უცნობი ველები: \2."),
    (r"(\S+) has unknown fields: ([^.]*)\. Date.*", r"\1: უცნობი ველები: \2. თარიღი და საცავი მეტამონაცემებში იწერება."),
    (r"'(.*)': kind is theme, motif or place", r"„\1“: kind არის theme, motif ან place."),
    (r"'(.*)': at is \[longitude.*", r"„\1“: at არის [გრძედი, განედი] გრადუსებში."),
    (r"'(.*)': a position needs its source.*", r"„\1“: ადგილს რუკაზე წყარო და ცდომილება სჭირდება."),
    (r"'(.*)' has no words", r"„\1“: სიტყვები არ უწერია."),
    (r"'(.*)': '(.*)' is too short.*", r"„\1“: „\2“ ძალიან მოკლეა ან ვარსკვლავი შუაში უზის. სიკვდილ* ნიშნავს ყველა სიტყვას, რომელიც ასე იწყება."),
    (r"class is one of: (.*)", r"კლასი უნდა იყოს: \1."), (r"direction is one of: (.*)", r"მიმართულება უნდა იყოს: \1."), (r"kind is one of: (.*)", r"kind უნდა იყოს: \1."),
    (r"A language model cannot prove a borrowing.*", "ენობრივი მოდელი ნასესხობას ვერ ამტკიცებს. ამას ადამიანი წყვეტს."),
    (r"Give a and b.*", "ორივე ადგილს სჭირდება document, from და to."),
    (r"A register needs at least two witnesses", "საჭიროა ორი მოწმე მაინც."),
    (r"Give the title of the work.*", "ჩაწერეთ ნაწარმოების სათაური და ველში source ის, საიდან იცით, რომ ტექსტები ერთი ნაწარმოებისაა."),
    (r"Every witness needs its own sign.*", "ყოველ მოწმეს თავისი ნიშანი სჭირდება: ასოები და ციფრები, პირველი ასო."),
    (r"A document stands twice in the register", "ერთი ტექსტი სიაში ორჯერ წერია."),
    (r"(\S+) is based on '(.*)', which is not another witness.*", r"\1 ეყრდნობა „\2“-ს, ის კი სიაში არ არის."),
    (r"A part needs a locus and a kind: (.*)", r"ნაწილს locus და kind სჭირდება: \1."),
    (r"Document (\S+) has a register of characters\. Name it first.*", r"№\1 ტექსტს პერსონაჟთა სია აქვს, ამიტომ სიაში პირველი დაწერეთ."),
)]


_SHEET = {"title": "სათაური", "question": "კითხვა", "introduction": "შესავალი", "sections": "მონაკვეთი", "steps": "ნაბიჯი", "limitations": "შეზღუდვა", "text": "ტექსტი", "trust": "სანდოობა", "view": "ხედი", "View": "", "int": "", "colour": "ფონი", "colours": "ფერი", "kind": "სახე", "groups": "ჯგუფი", "members": "წევრი", "name": "სახელი", "form": "ხედის სახე", "runs": "ანალიზი", "state": "არჩევანი", "opening": "დასაწყისი", "ground": "ფონი", "hidden": "დამალული", "direction": "მიმართულება", "beside": "მეორე სურათი", "side": "მხარე", "conclusion": "დასკვნა", "story": "", "proposal": "მონახაზი", "evidence": "ფაქტები", "needs": "რა უნდა იცოდეს მკითხველმა", "raises": "რა კითხვას აჩენს", "why_form": "რატომ ეს ხედი", "why_direction": "რატომ ეს მიმართულება", "uncertainty": "გაურკვევლობა"}


def sheet_errors(errors) -> str:
    """Where a sheet of a view or a story is not filled in rightly, counted from one."""
    known = {"missing": "არ არის შევსებული", "too_short": "ცარიელია", "string_too_short": "ცარიელია", "extra_forbidden": "ასეთი ველი არ არის", "literal_error": "ასეთი სახე არ არის", "string_type": "ტექსტი უნდა იყოს"}
    out = []
    for x in errors:
        place = " ".join(p for k in x["loc"] if (p := f"№{k + 1}" if isinstance(k, int) else _SHEET.get(k, str(k))))
        out.append(f"{place}: {known.get(x['type']) or refusal(x['msg'].removeprefix('Value error, '))}".removeprefix(": "))
    return "; ".join(dict.fromkeys(out))


def refusal(text: str) -> str:
    """Why something was refused. Rare cases stay in English, with the reason intact."""
    if m := re.match(r"Mark (\d+): (?!')(.*)", text, re.S):
        return f"{m[1]}-ე ნიშანი: {refusal(m[2])}"
    for p, r in _REFUSALS:
        if m := p.match(text):
            return r(m) if callable(r) else m.expand(r)
    return text
