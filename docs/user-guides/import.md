# Importing a text

## 1. Look at the file

```sh
gtrdh inspect my-text.docx
```

This saves nothing. It shows which reader was used, how many characters came out, which scripts occur, and what looks wrong. Read the problems before going on.

## 2. Fill in the record

```sh
gtrdh metadata template > my-text.yaml
```

Write only what you read somewhere, and say where. Delete the fields you did not look at. Under `rights`, set `may_store: true` only after reading the terms of the source. The form is explained in [the data dictionary](../data-dictionary/metadata.md).

## 3. Import

```sh
gtrdh import my-text.docx --record my-text.yaml --by "Your name" --source-url https://...
```

The answer gives the document number. The original is stored unchanged. If the import fails, the failed run stays in the database with its reason and nothing else is saved.

## 4. Use it

| Command | Does |
|---|---|
| `gtrdh list` | lists documents |
| `gtrdh show 1` | metadata, rights, layers, problems |
| `gtrdh text 1 --start 0 --end 300` | prints a passage, if the rights allow it |
| `gtrdh original 1 --out copy.docx` | writes the original back, byte for byte |
| `gtrdh provenance 1` | W3C PROV-JSON: file, run, software, person |
| `gtrdh metadata set 1 more.yaml --by "Your name"` | adds statements |
| `gtrdh import better.txt --document 1 --note "second proofreading" --by "Your name"` | adds a version |
| `gtrdh verify` | compares all files and texts with their fingerprints |

`inspect`, `import`, `list` and `show` take `--json`.

## Common refusals

| Message | What to do |
|---|---|
| not valid UTF-8 | find out the encoding and give it with `--encoding` |
| `may_store` is false | check the terms of the source and correct the record |
| already imported as document N | the same file is there; use that document |
| the name says one kind, the content another | rename the file after checking what it is |

Scanned pages have no text. They are stored and reported; recognition does not exist here yet. A PDF page without text is listed by number.

## Where the files are

In `~/.local/share/gtrdh/store`, or where `GTRDH_STORE` points. Back up this folder together with the database (`pg_dump`). Keep both outside the repository.
