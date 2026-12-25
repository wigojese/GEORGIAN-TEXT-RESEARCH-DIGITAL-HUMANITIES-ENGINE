# Changelog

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
