# Interface, pictures and reports

## Start the interface

```sh
export GTRDH_BY="Your name"
gtrdh app                    # prints an address with a key; open it in a browser on the same computer
```

| Option | Meaning |
|---|---|
| `--port 8017` | another port, if this one is taken |
| `--own-copies` | you hold these copies lawfully and read them on your own computer: every text is shown in full. Exports stay as closed as the rights records say |
| `--max-upload 50` | largest file in MB |

The page works only on the computer where the program runs. It loads nothing from the internet and sends nothing there. The key is new at each start and leaves the address bar after the page has opened. There are no accounts: whoever has the key works under your name, so do not pass the address on. For several users the program would need accounts and access rights, which do not exist.

## Read

Open a text under "საკითხავი". Click a word, or select a phrase, a sentence or a paragraph. With the keyboard: move into the text with Tab, then the arrow keys. Shift and a click extend the selection.

The margin shows the form and its readings, frequency, all places, characters, words of a theme list, passages shared with other texts, readings of other witnesses, marks and claims. It shows only what was analysed before. If a part is missing, that analysis was not run for this text.

The narrow column beside the text stands for the whole work. Red lines are the places of the chosen word; a click goes there.

## Analyse

Choose a section, a method, texts or a frozen corpus, and press "ანალიზის გაშვება". Every analysis is stored, also a failed one with its reason. Beside each result stands "როგორ დაითვალა": question, limits, warnings, settings, versions. "გამეორება" computes it again and says whether the numbers agree.

Some analyses need a form that a person fills in: list of theme words, register of characters, register of witnesses. The same page holds the form.

## Views and stories

"ხედის გახსნა" on the page of an analysis opens an interactive view. Under the picture stand the passages it rests on, the numbers as a table and how it was made. Give it a name and save it; a change makes a new version. The address of the page holds your choices.

Under a view you can export it as SVG, PNG, CSV or JSON and open a second picture beside it. When both pictures use one analysis, they can change together.

A story is made under "ამბები" with "ახალი ამბავი". On the left stands the plan, in the middle the words, on the right the picture; choices made in the picture belong to the section or step you are in. "ნახვა" shows the story without saving. "ფურცლად" opens the same story as a YAML sheet.

"მონახაზით დაწყება" makes a draft from the analyses you tick. The program can draft by rules, or prepare a brief that you copy to a language model; paste its answer back. Each section then shows the facts it rests on and any fault found. Accept or reject every one, and change what you like, before the story can be saved.

| Section | What the reader sees |
|---|---|
| `text` | plain text |
| `steps` | the picture stays, each paragraph sets its state |
| `travel` | the picture follows the scroll through the text (forms `falls` and `bridges`) |
| `across` | at least three pictures side by side, one under another on a phone |
| `explore` | the picture with all its controls |

```sh
gtrdh visual list
gtrdh visual save story.yaml --by "Your name"          # a view or a story
gtrdh visual brief --run 158 --run 193 --out brief.txt        # facts and rules for a language model, no passages
gtrdh visual draft --run 158 --by "Your name"                 # a draft made by rules
gtrdh visual propose answer.json --run 158 --run 193 --maker "model" --by "Your name"
gtrdh visual export --story 3 --out folder             # refused if a text is closed; --private for your own use
```

The folder needs a web server to open, for example `python3 -m http.server` inside it.

## Pictures and files

Each picture has an explanation and its numbers as a table. From the command line:

```sh
gtrdh draw RUN --out picture.svg              # the first picture
gtrdh draw RUN --picture NAME --out x.svg     # another one; a wrong name lists those that exist
```

CSV and JSON are there for every result, GraphML for networks, shared passages and likeness, GeoJSON for places of a theme list. If the rights record of one text forbids derived data, nothing of that result can be saved.

A place appears on the map if the list of words gives `at: [longitude, latitude]`, a source and how uncertain it is. The map has no borders: modern borders under an old text mislead, and we have no historical map with a clear licence.

## Reports

```sh
gtrdh report template > report.yaml
gtrdh report write report.yaml --out report.docx     # .pdf, .html, .md, .tei.xml or .json
```

The report has the 14 sections of the project plan. Numbers, methods, versions and warnings come from the stored runs. Context, interpretation and other explanations come from you: the program writes none, and what is empty is named as missing while the title says "draft". A source that was not read cannot be cited.

If a text may not leave the program, the report is refused. `--private` writes a copy for your own use and says so on the first page.

PDF is made with LibreOffice. Without it, write HTML and print it to PDF in the browser.

## Backup

A backup has two parts. Take both at the same time, and keep them on another disk.

```sh
pg_dump -Fc gtrdh > gtrdh.dump
cp -r ~/.local/share/gtrdh/store /path/of/the/backup/
```

To restore:

```sh
createdb gtrdh_restored
pg_restore --no-owner -d gtrdh_restored gtrdh.dump
GTRDH_DSN="dbname=gtrdh_restored" GTRDH_STORE=/path/of/the/backup/store gtrdh verify
```

`verify` compares every file and every text with its fingerprint. This was tried on 178 texts (1.5 million words): the dump took 17 seconds and 55 MB, the restore 24 seconds, and all fingerprints agreed.

## Delete a text

Stored texts cannot be changed. If a text must go, because rights were withdrawn or it was a mistake:

```sh
gtrdh delete 97                                        # shows what would go, deletes nothing
gtrdh delete 97 --reason "rights withdrawn" --yes      # for good
```

Everything that quotes the text goes with it: layers, words, readings, characters, and **every analysis that read it, also those of a whole corpus**, together with claims that rest on them. Run the others again without this text. Links between other texts stay. A record remains with the number, the person, the reason and the counts, without title and words.

Two things are not reached: backups and exported files, and a source file from which other texts were taken too. The command says when that is so.
