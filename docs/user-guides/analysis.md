# Preparing and analysing a text

Set your name once, then you need not write `--by` each time: `export GTRDH_BY="Your name"`. Every command that stores something is recorded with your name, its settings and the program version. Most take `--json`.

## 1. A layer to count on (optional)

```sh
gtrdh profiles                                   # what each profile changes
gtrdh normalize 1 --profile historical-letters   # adds a layer
gtrdh compare 1                                  # each place that differs from the source, and by which rule
```

The source layer stays as it is. `clean`, `historical-letters` and `modern` do not touch the spelling. `old-search` does, so it is only for finding words, never for statements about spelling or sounds. Your own profile is a YAML file with literal replacements; the form is in [preprocessing](../methodology/preprocessing.md).

## 2. Words and sentences

```sh
gtrdh tokenize 1 --period old        # old, middle, new or modern
gtrdh borders treebank.conllu --period old     # how well this works on a treebank you have
```

A later command uses the newest division unless you name a layer.

## 3. Lemmas and grammar

| You have | Command |
|---|---|
| a treebank file that is the text itself | `gtrdh annotate 1 --treebank --period old --convention UD_Old_Georgian-GLC` |
| treebanks of the same period | `gtrdh annotate 1 --forms a.conllu b.conllu --convention UD_Old_Georgian-GLC` |
| a modern text that may be sent out | `gtrdh annotate 1 --udpipe georgian-glc-ud-2.17-251125 --convention UD_Georgian-GLC` |

The second and third give a draft. `--convention` names whose dictionary forms are used; lemmas of two conventions cannot be counted together.

## 4. Looking at words

```sh
gtrdh concordance სიტყვისა --documents 1 --any-spelling
gtrdh analyse words --documents 1
gtrdh analyse word --documents 1 --set word=გული
gtrdh analyse collocates --documents 1 --set word=გული --set span=5
gtrdh analyse phrases --documents 1
gtrdh analyse lexis --documents 1
```

`gtrdh methods` lists all analyses with their settings and limits. `--set division=3` looks at the third chapter only, if the file marks chapters. Places are character positions in the counted layer; the concordance also gives the position in the original.

If the rights record does not allow passages, the concordance shows positions without text.

## 5. Comparing texts

A comparison needs a corpus: a named list of texts that no longer changes.

```sh
gtrdh corpus create stories --purpose "style of prose" --frame "stories of 1880-1910, one edition"
gtrdh corpus add stories 1 2 3 --label author=A --label genre=story
gtrdh corpus freeze stories
gtrdh analyse style --corpus stories
gtrdh analyse keywords --corpus stories --set label=author --set target=A
gtrdh analyse authorship --corpus stories --disputed 9
gtrdh analyse rolling --corpus stories --disputed 9
```

Label everything in which the texts differ: `author`, `work`, `genre`, `period`, `edition`, `translation`. The program warns when a label differs or is missing for some texts. Texts with the same `work` label are left out together in tests.

What the results mean, and when not to trust them, is in [the validation report](../methodology/analysis-validation.md). In short:

- A distance is not a probability, and a tree always shows groups.
- `authorship` answers "consistent with", "inconsistent with all" or "undecided". It refuses disputed texts under 1,000 words, and it stays undecided when it errs too often on the known texts of your corpus.
- Fewer than about 5,000 words in the disputed text means that "undecided" is the usual answer.

## 6. Keeping and repeating

```sh
gtrdh run show 12          # settings, versions, method card, all rows
gtrdh run repeat 12        # same texts, settings and seed; tells whether each number is the same
gtrdh analyse words --documents 1 --csv words.csv
```

The CSV file is written only if the rights record allows derived data to leave.
