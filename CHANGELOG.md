# Changelog

## 0.14.0 (2026-12-26)

- Three new forms: `levels` (the whole text, a chapter, a stanza), `map` (texts by nearness of style, and the true distances from one of them), `parallel` (the same passage in two texts, word by word).
- Stories: a section kind `pair` for pictures side by side, four kinds of opening, a ground colour for one section, sections kept hidden while they are not ready.
- An editor for stories on the page, with preview. The YAML sheet stays as another way.
- Two pictures can be compared side by side, from one analysis or two, with units and parameters in a table.
- Export of a picture as SVG or PNG, of its numbers as CSV, of its description as JSON, and of a view or story as a folder that works alone.
- Proposals: `gtrdh visual brief | draft | propose`. The program drafts a story by rules or writes a brief for a language model, checks the answer against stored results, and a person accepts, changes or rejects every section. Migration 0009.
- Accessibility: letters of coloured words are dark enough, lists do what a press in a dense picture does, pages work at 400% zoom, with wider text spacing, with the reader's own colours, and without motion.
- A picture on the first screen is drawn at once, the others one after another.
- The default form for characters is now `levels`.

## 0.13.0 (2026-12-26)

- Views: eight interactive forms of stored runs (`falls`, `matrix`, `bodies`, `distances`, `dial`, `strips`, `lines`, `bridges`). Each shows the passages behind it, its numbers as a table, and what it hides. The address keeps the choices.
- Stories to scroll through, made of views: `text`, `steps`, `travel`, `across`, `explore`. The page scrolls natively; on a phone horizontal sections stand one under another.
- Views and stories are saved in versions that never change. Deleting a text takes them along and names them first. Migration 0008.
- `gtrdh visual list`, `save`, `export`. An export obeys the rights records; `--private` writes a copy for own use.
- The interface has nine spaces and 29 sections, with the navigation on top, new letters and colours. The dark mode is gone.
- Small labels in pictures are 12 units instead of 11, and on a phone wide pictures scroll in their own frame instead of shrinking.

## 0.12.0 (2026-12-26)

- Visual stories are now findings, one after another, each with a figure and a note on trust, on a page that scrolls like any other. The forms of 0.11.0 are gone. Sheets of 0.10.0 and 0.11.0 must be written anew: `sections` with `figure` in place of `steps` with `scene`, and the kind `voices` is called `prose`.
- Stories can use runs over a corpus: nearness of style, passages shared with other texts, words that speak for an author. New figures for these, for who is named together, and for quotations in their places.
- Names in the headings of a poem and in the title of a work are not counted.

## 0.11.0 (2026-12-25)

- Visual stories have a new form. `verse` draws every line of the poem as a thread of 16 syllables, coloured by the length of its words. `voices` sets the whole work word by word, and only what is said aloud can be read. The two kinds no longer share one layout.
- New scene `borders` and new numbers: `{lines_once}`, `{high:odd}`, `{high:lines}`, `{high:border:4}` and the same for `low`.
- Notes of `voices` stand beside a chapter: `at: 3` in a step.
- A word at the end of a shortened quotation is no longer shown cut in two.

## 0.10.0 (2026-12-25)

- Visual stories: `gtrdh story` draws a page to scroll through from stored runs of one work. Two kinds, `verse` for poems in shairi and `voices` for prose. Numbers in the text come from the runs; a number that no run gives is refused.
- Method `verse` (experimental): syllables, high and low shairi by word borders, rhyme, comparison with chance.

## 0.9.0 (2026-12-25)

For trial use. It is not 1.0, because no specialist has checked a sample and nobody but its makers has used it.

Corrected after measuring:

- **Key words of two groups** (`keywords`, method version 2). The correction for many words was so strict that no word could ever pass. Now the largest difference in every shuffle is the measure. Results of older runs that said "not significant" say nothing.
- **One vote per author** in `keywords`. Before, one author with many texts made the whole group look different. `--set one_vote_per=no` gives the old way, with a warning.
- **Shared passages** (`reuse`, method version 2) need different words. "ხა ხა ხა ხა" is no longer a shared passage.
- Repeating a run compares measured numbers to nine digits. Rounding no longer counts as a difference.
- `authorship` warns for verse and old texts under 5,000 words. `grammar` is marked experimental.
- A treebank file with a damaged feature column is refused with its line number.

Runs made with version 1 of these two methods stay readable and are refused for repeating.

New: scientific validation with scripts and all results; a workbook for an independent reader; guides for installation, developers, methodology, models, data sets and reproducibility; known limitations; a short guide in Georgian.

## 0.4.0 (2026-12-25)

- Lists of words for themes and motifs, counted by text, chapter, period or character, and together with each other.
- Topics (NMF, LDA) with coherence, stability and a warning when one author makes the topic.
- Shared passages between all texts of a corpus, with a limit set on shuffled texts; tested with planted quotations.
- Collection of links between passages, with class, direction and a person's decision.
- Stretches with similar vocabulary. Semantic search was tested and left out.
- Register of witnesses; comparison of two or more witnesses word by word, without a base text; judgements by persons.
- TEI P5 export of texts and of witnesses with apparatus, read back before saving; import of one witness from an apparatus.
- Import reports passages of a hundred words or more that stand twice in a file.
- Interface in the browser, in Georgian, for one person on one computer: 26 sections, a reader with notes in the margin, forms, review of links and claims.
- Pictures of every analysis except lists, with explanation and numbers; SVG, CSV, JSON, GraphML, GeoJSON.
- Reports with 14 sections from stored runs: Word, PDF, HTML, Markdown, TEI, JSON.
- `gtrdh delete` removes a text and everything that quotes it. Backup and restore are described and were tried.

## 0.3.0 (2026-12-25)

- Direct speech by quotation marks, dashes and the particle -ო, with reporting verbs and, where named, the speaker.
- Headings of a text and, apart from them, proposed borders with reasons, measured on 47 works.
- Map of the narration by chapters or other units; pictures as SVG.
- Marks by readers in twelve schemes or an own one; comparison of two readings.
- Lemmas and forms corrected in a table; the draft and every change are kept.
- Claims with evidence, limits and other explanations, reviewed by a person; words of a language model are marked.
- Characters: candidates for names, register, mentions with case, open titles, relations with passages and review, networks for two definitions of "together", change over the text.
- Grammar counts that show what is unknown.
- One work of a Markdown collection can be imported alone (`--section`). Backslash escapes no longer split words.
- Import of long files with many paragraphs is much faster.

## 0.2.0 (2026-12-25)

- Normalization profiles as separate layers, with every changed place traceable; own profiles in YAML.
- Words and sentences by period, measured on five treebanks. Import of CoNLL-U treebanks.
- Readings from treebanks, from attested forms with marked guesses, or from UDPipe if the rights allow.
- Named corpora that are frozen with their word divisions.
- Concordance, word lists with dispersion, vocabulary measures, repeated phrases, collocates, key words.
- Five distances, checked against stylo 0.7.71; trees, stable groups, principal axes.
- Attribution check with known texts, with and without the true author; nearest author window by window.
- Every analysis is a stored run that can be repeated and compared.
- Long texts: the database checks positions in linear time. Before, a novel took minutes.
- The end time of a run is now the real one; before, it was the start of its transaction.

## 0.1.0 (2026-12-25)

- Import of TXT, Markdown, HTML, CSV, TSV, JSON, JSONL, DOC, DOCX, PDF with a text layer, EPUB, TEI/EpiDoc, ALTO and other XML; page images are stored without text.
- Decoding of the AcadNusx font encoding, with the original codes kept as a layer.
- Metadata in 31 fields, each with status, certainty and source; disputed values side by side; nothing overwritten.
- Rights record for each text, write-once file store, W3C PROV-JSON export, integrity check.
- Guard against publishing private data.
- Claude skill `georgian-text-research`.
