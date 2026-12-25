# Tests on real texts

These scripts are not part of the program and are not run by `pytest`. They need texts that are not in this repository.

| File | What it does |
|---|---|
| `known-authors.csv` | the 108 stories used: author, title, page revision on Georgian Wikisource, number of words |
| `known_authors.py` | who is the nearest author, with 7 feature sets, 5 distances and 4 text lengths; how often limits err |
| `against_stylo.py` | the same distances from our code and from the R package `stylo` |
| `chapter_borders.py` | do proposed borders meet chapter headings, by author left out; the 47 works are private, their titles are in the results |
| `names_in_treebanks.py` | how many names of a treebank are among the candidates |
| `planted_quotations.py` | quotations of known length and damage are put into real texts; how many are found |
| `collation_known_changes.py` | a text is changed in known places; how many changes our alignment and CollateX find |
| `tei_round_trip.py` | inscriptions read, written as TEI and read again: is the text the same |
| `tei_schema.py` | are our TEI files valid against `tei_all` |
| `export_texts.py` | writes the texts of a corpus to a file for the scripts below; keep it outside the repository |
| `unseen_authors.py` | the rule for authorship on works that took no part in making it; verse and old prose; prose against verse |
| `false_alarms.py` | tests of the program where the right answer is "nothing", and how large a difference must be to be found |
| `language_accuracy.py` | words, sentences, lemmas on treebank test files, with intervals |
| `two_copies.py` | one work in two digital copies: how far the numbers move |
| `repeat_runs.py` | stored analyses repeated in new processes and with other seeds |
| `speed.py` | time and memory for 100, 300 and 1,000 texts |
| `reader_sheets.py` | a workbook for an independent reader, and the count of the answers |
| `results/*.csv` | all results, not a selection |

The texts come from <https://ka.wikisource.org> (CC BY-SA 4.0), fetched on 25 December 2026. To repeat the test, fetch the revisions named in the CSV, remove wiki markup, the repeated title and the closing date line, and save a JSON list of objects with `author`, `title`, `rev` and `text`. Then:

```sh
python validation/known_authors.py texts.json results-directory
python validation/against_stylo.py texts.json          # needs R with stylo 0.7.71
```

The pages we opened do not name the edition they were typed from. So part of the difference between authors may be a difference between editors.
