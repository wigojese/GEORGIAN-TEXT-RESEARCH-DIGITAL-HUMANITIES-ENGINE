# Georgian Text Research & Digital Humanities Engine (GTR-DH)

A research tool for Old, Middle, New and Modern Georgian texts. Every number and every statement in it leads back to a passage, a recorded run or a publication that was read.

**State: 0.1.0, early.** Texts can be imported, described and kept. Nothing can be analysed yet.

| Phase | Part | State |
|---|---|---|
| 0-3 | Environment, literature, resources, architecture | done |
| 4 | Claude skill `georgian-text-research` | written; Claude Code loads it, structure tested. Whether Claude picks it by itself for the right questions is not tested |
| 5 | Import, metadata, provenance, storage | done |
| 6 | Unicode handling, normalization, tokens, morphology | not started |
| 7-11 | Word statistics, stylometry, narrative, characters, themes, text reuse, manuscripts | not started |
| 12-14 | Interface, validation, release | not started |

## Start

You need Python 3.12 or 3.13 and PostgreSQL 16. Old `.doc` files also need LibreOffice.

```sh
pip install -e ".[dev]"
git config core.hooksPath .githooks        # refuses commits with private data or keys
createdb gtrdh                             # another database: export GTRDH_DSN="..."
gtrdh db migrate
gtrdh inspect data/sample/sample.txt       # looks at a file, saves nothing
gtrdh import data/sample/sample.txt --record data/sample/sample.yaml --by "Your name"
gtrdh show 1
```

The guide is [docs/user-guides/import.md](docs/user-guides/import.md).

## What it will not do

- Change an original. Files are stored once under their SHA-256 value; corrected and decoded texts are separate layers that point back to it by position.
- Guess. An unknown encoding, an unverified font or an uncertain author is reported, not filled in.
- Publish texts. Imported files go to `~/.local/share/gtrdh/store`, outside this public repository. Each text has a rights record, and what the record does not allow is refused.

## Where things are

- `src/gtrdh/` the program, `migrations/` the database, `tests/` the tests
- `.claude/skills/georgian-text-research/` the skill for Claude Code
- `docs/architecture/` design, `docs/decisions/` why it is so, `docs/methodology/` rules of reading
- `docs/bibliography/` 229 works with a note on how much of each was read
- `docs/research/pilot-selection.md` proposed pilot texts

## Licence

Not chosen yet. Until there is a `LICENSE` file, the code is public to read and all rights stay with the owner.
