# Reproducibility

## What is stored with each run

Texts by layer and word division, all settings also when they are defaults, random seed, version of the method, of the program and of the libraries, who started it and when, all results, failures too. Files, texts and results cannot be changed later; the database refuses it.

## Repeat your own run

```sh
gtrdh run repeat 12
gtrdh verify                 # files and texts against their fingerprints
```

"The same numbers" means: words and whole numbers equal, measured numbers equal to nine digits. In the last digits another processor or number of threads may add up in another order. Measured: [scientific-validation.md](scientific-validation.md#does-the-same-run-give-the-same-numbers).

A run made with an older version of a method is refused and stays as it was. To see the old numbers again, install the version of the program named in `gtrdh run show`.

## Give your study to somebody else

1. Freeze the corpus and name its version.
2. Publish the report with run numbers, the CSV files if the rights allow, and the list of texts with edition and fingerprint (`gtrdh show ID --json`).
3. Name the version of the program and the commit.
4. If the texts may not be passed on, say where they can be had. With the same file the fingerprint is the same.
5. For your own archive: a dump of the database and the folder of files, [as described](../user-guides/interface-and-reports.md#backup). This holds the texts, so it is not for publication.

## Repeat our measurements

Each table in `docs/methodology/` names its script. `validation/README.md` says what each needs. The treebanks are open; the Wikisource stories can be fetched by revision number; the private texts cannot be had from us, so those figures can only be tried on other texts. The environment: Python 3.12, PostgreSQL 16, the libraries of `pyproject.toml`; exact versions stand in each run.

## What does not repeat

- UDPipe answers from a server that may change its model. The name of the model is stored.
- Answers of a language model. Store what it said, with the prompt.
- Judgements of people. That is why two readers are compared.
