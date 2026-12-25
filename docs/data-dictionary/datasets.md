# Data sets

What this project used, for what, and under which terms. **None of these texts is in the repository.** What is here: one sample text of our own (`data/sample/`), lists of titles and revision numbers, and measurements.

| Data set | Holds | Used for | Terms | Caution |
|---|---|---|---|---|
| [UD Old Georgian-GLC](https://github.com/UniversalDependencies/UD_Old_Georgian-GLC) | 1,232 sentences, 33,630 words, eight texts in copies of the 9th to 13th c. | learning readings (train, dev), testing (test) | CC BY-SA 4.0 | 376 sentences are marked as automatic drafts and were left out of learning |
| [UD Old Georgian-OGLauRo](https://github.com/UniversalDependencies/UD_Old_Georgian-OGLauRo) | 652 sentences, 11,817 words, Book of Ezra of the Oshki Bible | testing | README says CC BY-NC-SA 4.0, Zenodo CC BY-SA 4.0. We follow the stricter | drafts of a language model corrected by hand |
| [UD Old Georgian-MidGLauRo](https://github.com/UniversalDependencies/UD_Old_Georgian-MidGLauRo) | 422 sentences, 6,384 words, Amirandarejaniani and Rusudaniani | testing | CC BY-SA 4.0 | the same; the only Middle Georgian test file we know |
| [UD Georgian-GLC](https://github.com/UniversalDependencies/UD_Georgian-GLC) | 3,164 sentences, 60,182 words, mostly Wikipedia | learning, testing | CC BY-SA 4.0 | partly automatic |
| [UD Georgian-GNC](https://github.com/UniversalDependencies/UD_Georgian-GNC) | 1,878 sentences, 23,425 words, fiction and news | learning, testing | CC BY-SA 4.0 | another rule for the lemma of verbs than GLC: do not mix the scores |
| UD Georgian-GEOWIKI | 384 sentences, development branch only | looked at, not used | CC BY-SA 4.0 | columns are shifted in places and words do not match the text line |
| [Epigraphic Corpus of Georgia](https://epigraphy.iliauni.edu.ge/) | about 510 inscriptions, EpiDoc | import and TEI round trip, 489 to 501 files | CC BY-NC-SA 3.0 | some fields are empty |
| Georgian Wikisource, 108 stories by 11 authors | list with revision numbers: `validation/known-authors.csv` | rule and test of authorship | CC BY-SA 4.0 | the pages opened name no edition |
| Private collection of the project owner, 175 works, about 1.54 million words | old to new literature, prose, verse, drama | all tests on whole texts | private: not published, no long quotations | converted from PDF; no edition named; genre and period were assigned at import |

The Georgian Language Corpus (Ilia State University) and the Georgian National Corpus are two different resources, both looked at in Phase 2. Neither offers its texts for download, so neither was used. A search there, quoted by hand with its address and date, can be evidence in a claim.

## Labels

The labels of the private works (author, genre, period) come from the headings of the files and from reading. They are marked "uncertain" in the database. In the authorship tests they are the truth, so a wrong heading would count as an error of the method.

## Your own data set

Import with `gtrdh import`, collect with `gtrdh corpus`, freeze it. A frozen corpus keeps exact versions of text and word division. State in `--frame` how the texts were chosen: a corpus of what happened to be at hand does not speak for a period.
