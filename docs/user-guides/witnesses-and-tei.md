# Witnesses, variants, TEI

What the classes mean and how well it works: [methodology](../methodology/witnesses-and-tei.md).

## Compare witnesses

Import each witness as its own text and divide it into words with the same `--period`. Date, holder and shelfmark go into its metadata (`gtrdh metadata set`), with a source.

```sh
gtrdh witness template > witnesses.yaml                  # which texts belong together, by which sign
gtrdh witness add witnesses.yaml
gtrdh analyse collation --documents 3 176                # prints the number of the run
gtrdh variant show 628                                   # places with some text around them
gtrdh variant show 628 --kind lexical --kind word_order
gtrdh variant judge 628 17 B secondary --against A --reason "why" --by "Name"
```

Texts that are not registered can be compared too; the result then carries a warning. Judgements need the register.

A register joins texts under one work. If one of them already has a register of characters, name it first.

## Write TEI

```sh
gtrdh tei 3 --out shushanik.xml                          # one text; with the editor's layer if there is one
gtrdh tei 3 --layer normalized --out both.xml            # source and normalized text side by side
gtrdh tei 3 --characters --out names.xml                 # also the names of the register of characters
gtrdh tei --run 628 --lead A --out apparatus.xml         # all witnesses with apparatus
```

The rights record must allow the export (`may_export_text`). `--lead` names the witness that gives punctuation and paragraphs.

## Read TEI

```sh
gtrdh import edition.xml --record record.yaml                  # the lemma text
gtrdh import edition.xml --record record.yaml --section B      # what witness B reads
```

Where the apparatus does not name B, B is taken to agree with the lemma, as in printed editions. The import counts these places.
