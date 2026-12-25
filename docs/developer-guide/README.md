# Developer guide

Read [CONTRIBUTING.md](../../CONTRIBUTING.md) for the rules and [architecture.md](../architecture/architecture.md) for the reasons. This page says where to put your hands.

## Set up

```sh
pip install -e ".[dev]"
git config core.hooksPath .githooks                        # refuses commits with private data or keys
pytest                                                     # tests without a database
GTRDH_TEST_DSN="dbname=postgres" pytest                    # all tests; makes and drops its own database
pytest tests/unit/test_reuse.py -k planted                 # one of them
```

Tests that write PDF or read `.doc` need LibreOffice. The whole suite takes about two minutes; its files can run side by side, because each process makes its own database.

## Where things are

| Folder in `src/gtrdh` | Holds |
|---|---|
| `ingestion/`, `importer.py`, `store.py`, `legacy.py` | readers for each format; import in one transaction; files under their SHA-256; old fonts |
| `preprocessing/`, `preprocess.py`, `linguistic/` | normalization rules, words and sentences; writing them as layers; readings from treebanks |
| `analysis/`, `narrative/`, `characters/`, `themes/`, `editing/` | the methods. Pure functions first, then an `analyses.py` that turns them into recorded analyses |
| `texts.py`, `runs.py`, `study.py` | what an analysis gets and gives; the record of a run; corpora, running, repeating |
| `claims.py`, `readings.py`, `deletion.py`, `provenance.py`, `guard.py` | claims with evidence, corrections, deletion, origin, check of what git would publish |
| `charts.py`, `drawing.py`, `labels.py` | pictures as SVG, Georgian words for everything a person sees |
| `reporting/`, `app/`, `cli.py` | reports, local interface, command line |

## Add an analysis

1. Write the method as functions on lists of words, without the database, with tests on answers worked out by hand.
2. In the `analyses.py` of the folder write `_name(texts, p, seed) -> Output`: tables, facts, warnings. Take chance only from `seed`.
3. Register it as `Analysis(method(code, name, maturity, question, variables, assumptions, confounders, limits), _name, defaults, origin, needs)`. The card is shown to every user, so say what the method cannot do. Begin with "experimental".
4. Give it Georgian words in `labels.py`: name, question, settings, columns, warnings. A test fails if one is missing.
5. Give it a picture in `charts.py`, or a line there that says why not.
6. Measure it: a script and all results in `validation/`, a paragraph in `docs/methodology/`. Include trials in which there is nothing to find. Two of the faults found before the release were tests that could never, or would always, speak up; ordinary unit tests did not show it.
7. Name it in the skill, `SKILL.md`, with its label.

If a change moves a number, give the method a new version: `method(..., version="2")`. Old runs stay readable and are refused for repeating.

## Change the database

Add `migrations/000N_name.sql`. Never touch a file that was pushed: `gtrdh db migrate` compares fingerprints and stops. Rules that protect the originals are triggers in the database, not only checks in Python. New tables that point to a text need an index on that column, or deletion becomes slow.

Two traps met here: a trigger that reads a whole text for each row makes a long text quadratic, so try new checks on 50,000 words; and JSON objects do not keep the order of keys, so tables are stored as columns and rows.

## Release

1. `pytest` and `python src/gtrdh/guard.py` pass; run the scripts in `validation/` whose methods changed.
2. Raise the version in `pyproject.toml` and `src/gtrdh/__init__.py`, in `SKILL.md` and in the README; write the CHANGELOG.
3. Follow [installation.md](../user-guides/installation.md) from nothing in an empty folder.
