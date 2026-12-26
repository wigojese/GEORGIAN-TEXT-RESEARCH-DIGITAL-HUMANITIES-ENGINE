# Decision records

Records 1 to 16 were proposed on 24 December 2026 and approved on 25 December 2026. Records 17 to 23 were made while building Phases 4 and 5 and are open to objection.

## 1. One Python package with thin entry points
Options: (a) one package, one database, thin command line, API and interface; (b) files and notebooks only; (c) several services with Neo4j and a search engine.
Choice: (a). Option (b) is quicker to start, but it cannot enforce evidence and rights rules. Option (c) adds upkeep before there is data to justify it. DraCor reports dropping its all-in-one tool because upkeep took over, and moving to an API first.
Cost: the package needs discipline between modules; import rules are tested.

## 2. PostgreSQL 16 as the only database
Options: PostgreSQL; PostgreSQL with Elasticsearch; PostgreSQL with Neo4j.
Choice: PostgreSQL alone, NetworkX for graphs. In the volume test concordance took 2.7 ms on 5 million repeated words.
Review when: a real corpus passes 50 million words, or word-sequence queries become slow.

## 3. Rules live in the database, not only in code
Offsets, quotations, frozen corpora, finished runs, claim confirmation and external sending are checked by triggers.
Cost: loading is slower and migrations need care. Gain: a script, a notebook or a language model cannot go around the rule.
Limit: a database administrator still can. The rules prevent mistakes, not sabotage.

## 4. Four text layers, append-only
Diplomatic, corrected, normalized, analytical. A correction creates a new version. Storage grows; text is small.

## 5. Stand-off annotation with alternatives
Several analyses per word are kept, each from a named annotation set. Annotation is not written into the TEI file.
Alternative rejected: one best analysis per word, because Old Georgian automatic lemmas were right in only 61 to 68 percent of tested words.

## 6. TEI for exchange, database for work
TEI is the import, export and archive format. Searching and counting happen in the database.

## 7. Python 3.12
scikit-learn 1.10 and NetworkX 3.7 need 3.12 or later; hfst had no wheel for 3.13 when checked. 3.12 satisfies all three.

## 8. Language models propose, people confirm
Kind E, status "proposed", schema-checked output, quotations verified against the source. Provider can be changed.

## 9. Old Georgian annotation is a draft until checked
Follows from the Phase 2 measurements. The interface shows "draft" next to every such count.

## 10. Rights are data
Default is no permission. No licence found means search in the owner's interface only.

## 11. Attribution may end without an answer
Outcomes: consistent with a candidate, inconsistent with all, undecided. Distances are not shown as probabilities.

## 12. R is a checker, not a dependency
Python implementation compared with `stylo` on shared data. Work does not stop where R is missing.

## 13. Interface library is provisional
Svelte with Observable Plot, Cytoscape.js and OpenSeadragon. All are MIT, ISC or BSD licensed according to the npm registry on 24 December 2026. Final choice at Phase 12: see 52.

## 14. Every division of a text belongs to a set
Added after the second reading round. A set names scheme, guideline version and annotator or run. Alternative: one shared table of segments, rejected because a second annotator would overwrite or collide with the first.

## 15. Metre is an interpretation, syllables are a count
One article dates the dispute on Georgian verse back to 1731. The system counts syllables and stores competing metrical readings; it does not choose a school.

## 16. Collation describes, scholars judge
Software can show that a word is absent from a witness. Omission, addition and error need a named judge and a reason.

## 17. A TEI file gives two text layers
What stands in the witness, and the editor's reading, written in one pass so that their alignment is known. Alternative: compare the two finished texts afterwards. It was tried first and gave wrong pairs around spaces.

## 18. Old fonts are decoded only when their table is verified
AcadNusx is. The codes stay as a layer. Other fonts are reported. Alternative: decode everything that looks similar, rejected because a wrong letter would look like a real one.

## 19. Metadata are statements
Each value has a status, a certainty and a source. Disputed values stand side by side. A new statement replaces an old one in the view, not in the table. A field nobody looked at is different from a field that is unknown.

## 20. Failed imports leave a trace
The run is recorded before the text is read. On failure the run keeps the reason, and nothing else is saved.

## 21. A guard before every commit
The repository is public. Uploaded books, texts and keys are stopped by file place, file type, size and pattern. It lowers the risk of a mistake; it does not recognise a copyrighted text pasted into an allowed file.

## 22. A verse line may have several parses, or none
Correction to record 15 and to the first design, which said that the border of low shairi cuts words (ძლი|ერითა). In the syllabic and two-part schools the same half-line is 3+5, ძალითა | მით ძლიერითა, and no word is cut. A cut word belongs to stress feet only.

## 23. The skill cites only what was read
A test compares every citation in the skill with the reading status in the bibliography. Works known by abstract carry the word "abstract".

## 24. A text may be divided into words in several ways
Each division is kept with its rules, version and period, and analyses hang on one division. Alternative: one division per layer, rejected because a better tokenizer would silently change old results.

## 25. The search layer is not a text to quote or count
Old spellings are folded together only for finding words. No command chooses this layer by itself.

## 26. Readings from attested forms before a trained model
For Old Georgian a look-up in the open treebanks gave better lemmas than the available models, needs no graphics card, and says for each word whether it was seen or guessed. Alternative: train a tagger, deferred until corrected data exist.

## 27. A corpus is frozen with its word divisions
Otherwise a new tokenization would change a finished comparison. Labels are free, because each study differs, but the program warns about the usual confounders.

## 28. Eder's Delta as in stylo
The weights follow stylo 0.7.71 and not the shorter formula sometimes given, so that results can be compared with published work done in R.

## 29. Key words: Zeta for order, whole texts for the test
Log-likelihood is shown and not used for a decision, because it treats each word as independent.

## 30. Attribution limits are set per corpus and tried without the true author
The impostors score alone named somebody in up to 79 percent of the trials in which the author was missing. The limits now cover score and distance and may give at most 5 percent of known texts to a wrong author; error rates come from authors held out. If they are above 10 percent, the feature set is not used. Alternative: fixed limits from the literature, rejected because corpora differ and none is Georgian.

## 31. The concordance is not a run
It shows passages and measures nothing. All other analyses are runs.

## 32. Program marks and reader marks never share a set
Headings are source, proposed borders are a guess, a reader's division belongs to its reader. All three can be shown side by side. Alternative: one division with corrections, rejected because nobody could tell later who decided what.

## 33. Marks, registers, readings and claims are entered as files
A person fills in a YAML file or a table and enters it. Places are named by quotation, and a quotation that occurs twice is refused. Alternative: commands for each mark, rejected as slow and hard to check. The interface of Phase 12 will write the same data.

## 34. Nothing entered is changed; a new version is added
A set of marks, a register and a checked set of readings are each stored once. An analysis notes which one it used, so an old network can be repeated after the register was corrected.

## 35. Borders are proposed with learned weights, but with visible reasons
Six simple signals with weights from a logistic regression, tested without the author. Each proposal shows what each signal gave. A language model was not tried, because the texts may not leave.

## 36. Speakers are named only from the reporting clause
Turns are not given out by alternation. Precision was preferred to coverage, and the share of turns without a speaker is always printed.

## 37. A person writes the register of characters
The program proposes names and finds the places of names in the register. Fully automatic characters were rejected: Georgian writes no capitals, and a wrong merging of two persons spoils everything after it.

## 38. A shared title belongs to nobody
"The king" may be two men. Such a place keeps its candidates and is left out of all counts.

## 39. Being together is a measurement, a relation is a statement
Co-occurrence stays in the results of a run. The table of relations accepts only named kinds with a passage; "together" is not among them, and the database refuses to confirm a relation without evidence and without a recorded review.

## 40. Two definitions of "together" by default
The order of characters may turn round with the unit. The program prints both and their agreement.

## 41. Chance for pairs by shifting along the text
A test that treats paragraphs as independent makes one long scene look like many meetings. Sliding one person's places keeps the clusters. Alternative: hypergeometric test, rejected for that reason.

## 42. Themes are lists by a person, topics are nameless
The program counts the words of a list or shows words that keep company. It never prints the name of a theme that nobody gave. Alternative: names from a language model, rejected: they look like findings.

## 43. Shared passages by rare pairs of words, with a limit from shuffled texts
An own short implementation, because the tools that were read expect lemmas or English. The limit accepts one chance hit in a hundred instead of the single best one, since that one moved the limit from 28 to 40 between runs.

## 44. Classes of links describe wording; borrowing is a person's decision
The database refuses a direction or `demonstrable_borrowing` without a named person and a reason.

## 45. No semantic search
A multilingual sentence model was measured and found the right place far less often than shared words. It is documented and left out.

## 46. Collation without a base text
All witnesses are aligned as equals. The reading of the majority is only the point of comparison. Alternative: a base manuscript, rejected because it makes the others look like deviations.

## 47. Own alignment, checked against CollateX
Equally good in the test. Georgian spelling, gaps and fragments are part of the alignment. CollateX stays in the validation script.

## 48. Description and judgement are apart
Classes say what the letters show. Primary, secondary, omission and error are entered by a person with a reason.

## 49. Holder, shelfmark and date stand in one place
They are metadata with a source. The register of witnesses refuses them, so that they cannot contradict each other.

## 50. No TEI file leaves unread
The program reads its own file back and compares it before saving.

## 51. Files are searched for passages that stand twice
Found in five of the uploaded files, up to a whole work. It is reported at import and never repaired silently.

## 52. Plain JavaScript and pictures drawn by the program
Replaces 13. The same picture is needed in the interface, in Word and in PDF, so the program draws it once as SVG. With that, chart and network libraries had nothing left to do, and one page without a build step is easier to keep alive for years. Given up: dragging nodes of a network and zooming. OpenSeadragon comes back when there are manuscript images.

## 53. A local page with a key
The interface listens on 127.0.0.1 only. A new key at each start, a check of host and origin, a strict content policy and a size limit keep other programs and web pages out. It is not made for several users.

## 54. The owner may read own copies in full
A rights record may allow only short passages. `--own-copies` lifts this for reading on the owner's computer. Export, reports and external services stay closed.

## 55. A report writes no interpretation
It joins stored runs, claims and the words of the person. Empty parts are named as missing. A report on closed texts exists only as a private copy that says so.

## 56. PDF through LibreOffice
Word, PDF and HTML come from the same blocks. LibreOffice shapes Georgian correctly and was already needed for `.doc` files.

## 57. A map without borders
Modern borders under an old text mislead, and no historical map with a clear licence was found. Points need a source and a statement of uncertainty.

## 58. One way to delete
Texts and results are immutable, but rights can be withdrawn. `gtrdh delete` follows the foreign keys from the text outwards and takes every analysis that read it, because results quote. Alternative: blanking the text only, rejected because quotations stay in results.

## 59. Many words are tested by the largest difference in every shuffle
Replaces the multiplication of p-values in `keywords`. With thousands of words and some thousand shuffles a multiplied p can never be small, so the test was blind. Both ways keep the rate of false alarms; only this one still finds something. Measured in `validation/results/false-alarms.csv`.

## 60. One author has one vote unless the question is the author
In `keywords` a warning was not enough: groups of authors drawn by lot "differed" in 100 of 100 trials. The setting `one_vote_per` is now `auto`. `no` gives the old way, with a warning. Texts of unknown authors are not joined.

## 61. A repeated word is one shared word
In `reuse` the least number of shared words counts different words. Set phrases with real repetition still pass if four different words agree.

## 62. A repeated run may differ by rounding
Topics moved by 1.6e-15 with another number of computing threads. A repeat is called the same if all words and whole numbers are equal and measured numbers agree to nine digits.

## 63. The version is 0.9, not 1.0
All planned phases are built, tested and measured. 1.0 waits for two things that the authors of a program cannot do themselves: an independent reader's check, and use by researchers on their own computers.

## 64. Shairi is called by word borders, not by stress
Stress is not written, and schools place it differently. Word borders are in the text. The label stays "experimental" until a specialist has marked stanzas to compare with.

## 65. A visual story is one file with templates by kind of work
Each kind of page is drawn by hand for one property (rhythm of a poem, voices of a prose work), because a general chart page would say little about a work. The sheet holds the words of a person, the runs give the numbers. Fonts are inside the file, so the page needs no network and tells no server who reads it. Alternative: a chart library with a general page, rejected for weight and sameness.

## 66. The text itself is the picture of a visual story
The first two pages drew the works as something else (a tiger skin, a mountain ridge) in one shared layout, and Irakli did not like them. Now the marks are the words and lines of the work in their order: syllables as threads for verse, spoken and silent words for prose. The picture needs no explanation of a metaphor, and each kind has its own structure. Quotations stay within the rights record as before; the length of a word in letters or syllables is a derived number.

## 67. A visual story states findings
The second pages (record 66) were rejected too: Irakli could not tell what the page of a story showed, found too little information (no connections, stylometry or findings about the text) and disliked the scrolling. A story now says first what the work is, then lists what was found. Figures are plain forms drawn as HTML by the program: bars, ticks along the text, arcs between names, pairs of passages. They can be read without touching anything. Nothing is fixed to the screen while the page moves. Noto Sans Georgian is the letter of the page, Noto Serif Georgian only that of quotations. Colour marks persons and kinds of verse, black marks the work in question, and each work has one ground colour behind its title.

## 68. A form is chosen by the question and belongs to a family
A general chart component would make all pages alike. Each form is a module of its own with one interface (`setup`, `draw`, `progress`), and forms of one family share data and state. Alternative: a chart library with settings, rejected because the forms that were accepted (falling lines, bodies of polygons, a two-sided dial, the text itself) are not in any.

## 69. No framework and no scroll library
Position `sticky`, native scrolling and about sixty lines of our own cover the five kinds of section. GSAP, Lenis and Scrollama were compared: they add weight and a second notion of scrolling, and the program must work without network. Svelte or React would mean a build step for one local page.

## 70. Saved views and stories are versions
Like texts and results, they are not overwritten: a change is a new row that names the one it replaces, and only the newest can be changed. A reader who cites a view finds the same picture again.

## 71. An exported view carries its passages, so it obeys the rights records
Export is refused if any text forbids derived data. `--private` writes a marked copy. Nothing in the program uploads it.

## 72. Three open typefaces
Noto Sans Georgian for posters, Noto Serif Georgian for reading and old scripts, Google Sans for the interface and numbers (with `tnum`; its default figures differ in width). All are under OFL 1.1 and packed as WOFF2 with their licences. FiraGO has no Mtavruli capitals. Loos Georgian is commercial and was not bought.

## 73. Light surfaces only
Asked for by the project's owner. The dark mode was removed instead of being kept half finished.

## 74. Zoom changes what is shown, not its size
`levels` shows a text as columns of stanzas, then a chapter as cells with names, then the words of one stanza. A magnifying zoom was rejected: larger squares say nothing new. The place in the text stays marked on a strip, and Escape leads one level up.

## 75. The map of styles always says how much it keeps
Two dimensions hold only a part of the differences between texts. The form states that part and, when a text is chosen, leaves the map and sets the others at their true distance from it.

## 76. A proposal is not a story
A draft is stored apart, with the facts it was given and who wrote it, and can never be changed. `decide` makes a story only when every section was accepted or rejected, records what was edited, and refuses a faulty section that was left as it was. Alternative: saving drafts as stories with a mark, rejected because a mark is easily overlooked.

## 77. The program does not call a language model
Its brief holds derived numbers, names and titles, no passages, and a person carries it to a model. The rights records of texts do not allow sending them to an external service, and a brief is refused if a text is closed to derived data. The check finds numbers that no cited fact holds, quotations that stand in no text, and pictures that cannot be drawn. It cannot judge an interpretation, and numbers written as words escape it.

## 78. The recommended direction follows the shape of the data
The rules in `compose.recommend` look at chapters, distances, periods and parallel passages, and state their reason. The genre of the work is not an input.

## 79. Dense pictures have lists beside them
A column of 18 pixels is too narrow for a finger. The forms keep their proportions, and the choice can be made in a list with the same effect. Column widths that fit a finger would cut the poem into pieces.
