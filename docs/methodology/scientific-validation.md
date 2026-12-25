# Scientific validation

Measured on 25 December 2026, version 0.9.0. This page says for each part of the program what was asked of it, on what material, what came out and what that does not show. Details of earlier measurements are in the pages named in the table. All results, also the bad ones, are in `validation/results/`; the scripts are in `validation/`.

**What is missing most:** an independent reader. Where a person had to judge, the judge was so far the language model that wrote the program. Such checks find errors; they do not prove quality. Sheets for a reader are ready, see the end of this page.

## Material that was not used for building

| Material | Used here for | Size |
|---|---|---|
| Test files of five Universal Dependencies treebanks | words, sentences, lemmas, parts of speech | Old 1,028, Middle 422, Modern 1,311 sentences |
| Works from a private collection that are not among the 108 Wikisource stories with which the authorship rule was made | authorship | 28 works, 9 authors |
| The same works in two digital copies | how much typing and edition move the numbers | 53 pairs |
| Real texts put together so that nothing can be there | false alarms | up to 175 works, 1.5 million words |

The private texts, the treebanks and the Wikisource pages are not in this repository.

## Authorship on unseen works

- Question: is the text consistent with one of the known authors, and does the method stay silent when the author is missing?
- Variables: the 200 and the 500 most frequent words, Cosine Delta, impostors score and distance.
- Comparison corpus: 58 works by 8 or more authors set the limits; the 28 unseen works took no part in this.
- Script: `validation/unseen_authors.py`. Intervals: Wilson, 95 percent.

| | 200 words | 500 words | both sets agree |
|---|---|---|---|
| nearest text is by the right author | 23 of 24 | 22 of 24 | |
| right author named | 12 of 24 (31-69%) | 12 of 24 (31-69%) | 10 of 24 (24-61%) |
| wrong author named | 0 of 24 (0-14%) | 0 of 24 (0-14%) | 0 of 24 |
| author not in the corpus, but a name given | 1 of 28 (1-18%) | 0 of 28 (0-12%) | 0 of 28 (0-12%) |

This confirms the rates of the first test, from which the rule was made: the method seldom names a wrong author and is silent in about half of the cases. The program asks both feature sets to agree. The one name given to a stranger, *Irine's Happiness* by Davit Kldiashvili, came from one set only. The one work whose nearest neighbour was wrong with both sets, *The Outcast* by Vazha-Pshavela, is a play among stories.

What limits it:

- **Verse.** Two stretches of 1,000 words from one poet's book were nearest to each other in 3 to 8 of 18 cases, at 2,000 words in 8 to 10 of 14.
- **Old prose** (lives of saints): 9 to 10 of 22 at 1,000 words, 12 to 13 of 14 at 2,000, 10 of 10 at 5,000. These are stretches of one book, so subject and copyist help: an upper bound.
- **Prose against verse.** With only the verse of ten poets to compare, the prose of a poet was nearest to that poet in 2 to 4 of 9 cases. Do not compare across genres.
- The program now warns when a text of verse or old prose has fewer than 5,000 words. The method keeps the label "experimental".

## False alarms and missed differences

Each trial was built so that the right answer is "nothing". A test at 5 percent may then speak up in about 5 of 100 trials. Script: `validation/false_alarms.py`.

| Test | Trials | Alarms |
|---|---|---|
| `keywords`, texts of one author dealt into two groups of 5 | 100 | 4 |
| the same, two groups of 7 | 100 | 3 |
| `keywords`, 18 authors dealt into two groups, one vote per author | 100 | 1 |
| the same with one vote per **text** | 100 | **100** |
| `network` and `themes`, "together": words of one novel against words of another | 102,425 pairs | 2.3% |
| `topics`: all words dealt out by lot | 12 topics | 0 called "holds" |
| `reuse`: half of the texts written backwards | 2,322 passages in the true texts | 55; 8 of them above the class `shared_expression`, against 459 |

How often `keywords` finds a word that really is more frequent in one group:

| Groups | The word, per 10,000 | twice as frequent | four times | eight times |
|---|---|---|---|---|
| 7 against 7 texts | 10 | 3% | 53% | 98% |
| 7 against 7 texts | 40 | 23% | 100% | 100% |
| 20 against 20 texts | 10 | 84% | 100% | |
| 20 against 20 texts | 40 | 100% | 100% | |

So with fewer than ten texts on a side "not significant" means "not known". The intervals beside each word are for that word alone. Among the 300 highest ranked words 13 to 31 percent of them missed zero although the groups were dealt by lot; use the corrected p, not the interval, to choose words.

### Three faults found here and corrected

1. **`keywords` could not find anything.** The p-value was multiplied by the number of words tested. With 9,999 shuffles it cannot be smaller than 0.0001, and with 2,000 words that gives 0.2. A word planted four times as often in one group was found in 0 of 100 trials. Now every shuffle is compared by its largest difference among all words, which keeps the error rate and finds the word. For the works of Aleksandre Kazbegi against 64 others the old test gave no word, the new one gives words such as წყნარად, ერთბაშად and დაუმატა.
2. **One author could make a "period" or a "genre".** The program only warned about it. Now several texts of one author have one vote unless you switch this off, and texts of unknown authors stay apart.
3. **Laughter was a quotation.** In `reuse` the word ხა counted anew each time, so "ხა, ხა, ხა" with one more word passed as a shared passage. Now the shared words must be different words. The corpus of 175 works has 4,716 passages instead of 4,957; nearly all that went were in the class `shared_expression`.

`keywords`, `reuse` and `grammar` therefore have method version 2. Runs of version 1 stay as they are and cannot be repeated with the new program; run the analysis again.

## Language of four periods

Script: `validation/language_accuracy.py`. Intervals from drawing blocks of 20 neighbouring sentences again. For lemmas and parts of speech the word borders were given and punctuation counts.

| Test file | Words F1 | Sentences F1 | Lemma % | Part of speech % |
|---|---|---|---|---|
| Old, GLC | 0.995 (0.991-0.997) | 0.974 (0.951-0.992) | 82.7 (81.3-84.2) | 79.9 (78.1-82.0) |
| Old, OGLauRo | 1.000 (0.999-1.000) | 0.619 (0.534-0.693) | 79.3 (77.5-80.8) | 78.3 (76.4-79.9) |
| Middle, MidGLauRo | 1.000 | 0.914 (0.876-0.950) | 71.3 (69.5-72.9) | 73.2 (71.7-74.7) |
| Modern, GLC | 0.998 (0.998-0.999) | 0.975 (0.951-0.994) | 92.5 (90.8-93.8) | 92.0 (90.2-93.4) |
| Modern, GNC | 1.000 | 0.948 (0.926-0.969) | 82.7 (82.0-83.4) | 82.2 (80.7-83.5) |

- **Nothing was measured for the nineteenth century**: we know of no open annotated text. The reader's sheets are meant to give the first figures.
- 11 of 481 test sentences of Modern GLC also stand in its training part. Without them the lemma figure is 92.3.
- In 64 works of new prose made from PDF files, 5 percent of the sentence ends stand at a line break without an end mark. Many are headings, others are page borders that cut a sentence in two. In single works it is up to 11 percent. Sentence length in such files is too low.
- The treebanks give few authors and mostly religious prose for Old Georgian. Original and translated works are not marked in them, so the difference was not tested.

## Two copies of one work

Script: `validation/two_copies.py`. 53 works of new prose, each in a private file and on Wikisource.

- In all 53 the nearest text was the other copy. The distance between copies was at most 0.018; to the nearest other work it was 0.67 in the median.
- The variety of vocabulary (`mattr`) moved by 0.0001 in the median and 0.008 at most, against a spread of 0.028 between works.
- 26 pairs are practically identical, so they probably go back to one edition. For the six most different ones, which share 69 to 86 percent of their sequences of four words, the results above hold too.

For these measures an unnamed edition of a modern text matters little. For old texts there is one pair only, the Martyrdom of Shushanik: see [witnesses-and-tei.md](witnesses-and-tei.md).

## Does the same run give the same numbers?

Script: `validation/repeat_runs.py`. Each stored analysis was repeated in a new process with another hash seed and one computing thread instead of four.

- First pass, up to two runs of each of 20 methods: 36 of 40 the same. Two runs of old method versions were refused, as they should be. Two topic models differed by 1.6e-15, which is rounding. The program called that "different"; now it compares measured numbers to nine digits.
- After that, the newest run of each of the 20 methods: 20 of 20 the same.
- With five other random seeds `authorship` gave the same answer five times for the one text tried, and `keywords` the same 11 words five times.

The table in `validation/results/` holds the second pass. All of this was one computer. Another processor was not tried.

## Time and memory

Script: `validation/speed.py`. Texts of 5,000 words cut from new prose, 4 processor cores, 16 GB of memory, other work running beside it.

| Step | 100 texts, 0.5 million words | 300 texts, 1.5 million | 1,000 texts, 5 million |
|---|---|---|---|
| import and division into words, four files at once | 23 s | 70 s | 185 s |
| size of the database | 156 MB | 430 MB | 1.4 GB |
| `words` | 10 s | 39 s | 138 s |
| `lexis` | 4 s | 9 s | 40 s |
| `word` | 4 s | 8 s | 30 s |
| `style` | 5 s | 13 s | 45 s |
| `keywords` | 10 s | 22 s | 104 s |
| `topics` | 20 s | 46 s, 1.5 GB of memory | 127 s, 5.7 GB of memory |
| `reuse` | 11 s | 67 s, 1.0 GB | 516 s, 4.2 GB |

Without a figure for memory the step stayed under 2.2 GB. The figure for `reuse` with 1,000 texts was taken alone, after the first run had met a time limit. These texts are cut from one pool of prose and share much, so real texts should need less for it. On a computer with 8 GB, topics and shared passages of a thousand texts may fail: take fewer texts at once.

## Every module

| Module | Question | Compared with | Result | Label | Where |
|---|---|---|---|---|---|
| import, original | is the text kept as it was? | the file, by SHA-256 and letter by letter | tests for each format; 175 works checked | in use | `tests/integration/test_import.py` |
| Unicode, normalization | can each change be undone? | the source layer | tests: every position leads back | in use | `tests/unit/test_normalize.py` |
| words, sentences, lemmas | see above | treebanks | see above | words tested; lemmas drafts | [preprocessing.md](preprocessing.md) |
| `words`, `word`, `lexis`, `phrases`, `collocates` | do the numbers follow the definitions? | values worked out by hand | equal | tested | `tests/unit/test_lexical.py` |
| `keywords` | false alarms, missed words | groups by lot, planted words | see above | tested | here |
| `style` | are the distances right? | R package stylo 0.7.71 | largest difference 6.4e-12 | tested | [analysis-validation.md](analysis-validation.md) |
| `authorship` | see above | works of known authors | see above | experimental | here, [analysis-validation.md](analysis-validation.md) |
| `rolling` | does the author change inside a text? | invented texts only | not measured on real texts | experimental | |
| `speech` | is direct speech found? | reading by the model that wrote it | errors listed, no rate | tested on signs, not on readers | [narrative-and-characters.md](narrative-and-characters.md) |
| speakers | who speaks? | the same reader | 80 of 82 right; most turns stay open | experimental | the same |
| `divisions` | are chapters found? | headings of 47 works | 31-38% found, 31% of proposals right | experimental | the same |
| `names` | are names among the candidates? | names in five treebanks | 23 of 40 at best, 6 of 25 at worst | experimental | the same |
| `network` | chance of being together | words of two novels | 2.3% false alarms at 5% | experimental | here |
| `themes` | places of listed words | the same test | the same | tested | here |
| `topics` | do topics come from noise? | words dealt by lot | none of 12 held | experimental | here |
| `reuse` | planted and impossible passages | planted quotations; texts backwards | see above and there | tested | [themes-and-shared-passages.md](themes-and-shared-passages.md) |
| `likeness` | like vocabulary | no truth known | not measured | experimental | |
| `collation` | right pairs of words | known changes; CollateX 2.3 | 95-99.7% found, equal to CollateX | tested | [witnesses-and-tei.md](witnesses-and-tei.md) |
| TEI | is the text the same after writing and reading? | 489 inscriptions | 474 letter by letter | tested | the same |
| interface | does each section work? | a list of steps in one browser | no errors | not tested with users | |

Confounders are named on the card of each analysis: `gtrdh methods`, or the lines "limits" in the interface.

## The safeguards asked for

| Safeguard | Where |
|---|---|
| confidence intervals, bootstrap | groups in `keywords` and `themes`, ranks in `network`; here for all rates |
| permutation tests | `keywords`, `style`, `authorship`; shifts along the text in `network` and `themes` |
| correction for many comparisons | `keywords`. **Not** in `network` and `themes`: the result says so |
| cross-validation, leakage | texts of one work are left out together; limits judged on authors who took no part; repeated sentences counted above |
| class balance | share of the largest author and mean by author beside each accuracy |
| calibration | the limits of `authorship` are set on each corpus. Its score is not a probability, and the program says so |
| sensitivity | feature lengths in `style`, two definitions of "together" in `network`, stability in `topics` |

## What an independent reader can add

`validation/reader_sheets.py` makes a workbook with four sheets: 60 shared passages (12 of them decoys), 45 speakers, 38 paragraphs with marked speech and 40 stretches divided into sentences. A person who knows the literature fills in one column. The same script counts the answers, with intervals, and the agreement of two readers. The workbook quotes texts and stays outside the repository.

Until this is done, no figure on speech, speakers or the worth of shared passages should be called accuracy.
