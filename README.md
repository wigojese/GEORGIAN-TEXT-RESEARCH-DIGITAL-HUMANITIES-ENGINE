# Georgian Text Research & Digital Humanities Engine (GTR-DH)

A research tool for Old, Middle, New and Modern Georgian texts. Every number and every statement in it leads back to a passage, a recorded run or a publication that was read.

**State: 0.14.0, for trial use.** The software runs and its methods are measured, but no specialist has checked its judgements yet, so it is not called scientifically complete: [known limitations](docs/known-limitations.md). Texts can be imported, described, searched, counted and compared. Direct speech, narrative units, characters and their networks can be studied together with a reader. Themes, motifs and shared passages can be followed through a corpus. Witnesses of a text can be compared word by word and written as TEI. All of this can be used from a Georgian interface in the browser, and reports come out as Word, PDF, HTML, Markdown, TEI or JSON. One work can also be shown as a visual story, a page to scroll through.

| Phase | Part | State |
|---|---|---|
| 0-3 | Environment, literature, resources, architecture | done |
| 4 | Claude skill `georgian-text-research` | written; Claude Code loads it, structure tested. Whether Claude picks it by itself for the right questions is not tested |
| 5 | Import, metadata, provenance, storage | done |
| 6 | Unicode handling, normalization, words, sentences, morphology | done; lemmas and grammar of Old and Middle Georgian are drafts, [measured](docs/methodology/preprocessing.md) |
| 7 | Frequencies, concordance, word statistics, stylometry, comparison | done; tested on prose of 1880 to 1930, [measured](docs/methodology/analysis-validation.md) |
| 8 | Narrative and grammar: speech, borders, narrative map, reader marks, corrected readings, claims with evidence | done; what is recognised and what is not is [measured](docs/methodology/narrative-and-characters.md) |
| 9 | Characters: names, register, relations with passages, networks, change over the text | done; pronouns are not resolved |
| 10 | Themes and motifs by word lists, topics, shared passages between texts, links with review | done; [measured](docs/methodology/themes-and-shared-passages.md), search by meaning tested and left out |
| 11 | Witnesses, variants, TEI import and export | done; [measured](docs/methodology/witnesses-and-tei.md) |
| 12 | Interface with 29 sections, pictures, reports, backup and deletion | done; tried in one browser, not yet with other users |
| 13 | Scientific validation: unseen works, trials with nothing to find, three periods of the language, two copies of one work, repetition, speed | done, [results](docs/methodology/scientific-validation.md); an independent reader is still missing |
| 14 | Installation, guides, methodology, models, data sets, limitations | done; licence and publication are open |
| 15 | Visual stories of single works; shairi and rhyme | findings with figures, for verse and prose; the [verse method](docs/methodology/verse.md) is experimental |
| 16 | Interactive views and scrolled stories, studio, reviewed proposals | eleven forms; tried in one browser, not on real phones or with a screen reader |

## Start

Step by step: [installation](docs/user-guides/installation.md). ქართულად: [მოკლე სახელმძღვანელო](docs/user-guides/quick-guide-ka.md).

You need Python 3.12 or 3.13 and PostgreSQL 16. Old `.doc` files and PDF reports also need LibreOffice.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e .
createdb gtrdh                             # another database: export GTRDH_DSN="..."
gtrdh db migrate
gtrdh inspect data/sample/sample.txt       # looks at a file, saves nothing
gtrdh import data/sample/sample.txt --record data/sample/sample.yaml --by "Your name"
gtrdh show 1
gtrdh tokenize 1 --period modern --by "Your name"
gtrdh analyse words --documents 1 --by "Your name"
gtrdh app --by "Your name"                 # the interface: open the printed address
```

Guides: [import](docs/user-guides/import.md), [analysis](docs/user-guides/analysis.md), [narrative and characters](docs/user-guides/narrative-and-characters.md), [themes and shared passages](docs/user-guides/themes-and-links.md), [witnesses and TEI](docs/user-guides/witnesses-and-tei.md), [interface, reports, backup, deletion](docs/user-guides/interface-and-reports.md), [visual stories](docs/user-guides/visual-stories.md).

For judging a result: [research methodology](docs/methodology/research-methodology.md), [validation](docs/methodology/scientific-validation.md), [models](docs/methodology/models.md), [data sets](docs/data-dictionary/datasets.md), [reproducibility](docs/methodology/reproducibility.md). For changing the program: [developer guide](docs/developer-guide/README.md).

## What it will not do

- Change an original. Files are stored once under their SHA-256 value; corrected and decoded texts are separate layers that point back to it by position.
- Guess. An unknown encoding, an unverified font or an uncertain author is reported, not filled in.
- Name an author with certainty. The attribution check has three answers, one of them "undecided", and it measures its own errors on your known texts first.
- Publish texts. Imported files go to `~/.local/share/gtrdh/store`, outside this public repository. Each text has a rights record, and what the record does not allow is refused.

## Where things are

- `src/gtrdh/` the program, `migrations/` the database, `tests/` the tests
- `.claude/skills/georgian-text-research/` the skill for Claude Code
- `docs/architecture/` design, `docs/decisions/` why it is so, `docs/methodology/` rules of reading
- `validation/` tests on real texts with all results
- `docs/bibliography/` 230 works with a note on how much of each was read
- `docs/research/pilot-selection.md` proposed pilot texts

## Licence

Not chosen yet. Until there is a `LICENSE` file, the code is public to read and all rights stay with the owner.
