# Changelog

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
