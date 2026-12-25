# Reading a story: speech, structure, characters

First divide the text into words: [preparing a text](analysis.md). The program finds signs and counts them. What a scene is, who tells the story and who belongs to whom is decided by a reader and stored under the reader's name.

Set your name once: `export GTRDH_BY="Name"`. In the examples 1 is the number of the document.

## 1. What the program finds by itself

```sh
gtrdh analyse speech --documents 1            # direct speech by its signs
gtrdh analyse divisions --documents 1         # headings of the text; proposed borders, apart
gtrdh analyse narrative --documents 1         # a map: speech, sentence length, time words, looking back
gtrdh analyse grammar --documents 1           # parts of speech and forms, with what is unknown
gtrdh draw 12 --out map.svg                   # picture of run 12
```

`narrative` works by chapters if the text has them, else by ten equal parts. Other units: `--set units=paragraphs`, `words:500`, `parts:20`, or `set:7` for a division you made.

To read a place: `gtrdh text 1 --layer normalized --start 5236 --end 5400`.

## 2. Your own division

```sh
gtrdh units template 1 --scheme tempo > tempo.yaml
gtrdh units add 1 tempo.yaml
gtrdh units show 7
gtrdh units compare 7 8                       # two readers, or one reader twice
gtrdh analyse narrative --documents 1 --set marks=7,8
```

The file names a scheme, the rule you followed (`guideline`), and marks. A mark is placed by quoting the text:

```yaml
scheme: order
guideline: ერთი მონაკვეთი, სანამ მოქმედების დრო არ შეიცვლება
marks:
  - {kind: analepsis, from: "მოაგონდა ის დღეები", to: "შეასხამდნენ იმას", certainty: probable, note: ანზორას მოგონება}
```

| Scheme | Labels |
|---|---|
| parts | chapter, episode, scene, non-scene, frame |
| tempo | scene, summary, ellipsis, pause, stretch |
| order | present, analepsis, prolepsis, simultaneous, unclear |
| repetition | once, repeated, habitual, unclear |
| levels | main, embedded, frame, unclear |
| narrator | first-person, third-person, we, unclear |
| perspective | knows-more, bound-to-character, outside, unclear |
| reliability | doubtful, contradicts-itself, admits-not-knowing |
| speech | direct, indirect, free-indirect, reported-act, thought |
| description | description, commentary, action, dialogue |
| events | change-of-state, process, state, non-event |
| plot | opening, complication, turning-point, climax, resolution, closing |
| own:NAME | your own labels |

The labels are names for your guideline, not a theory. Marks may overlap. If `to` is missing, a mark reaches the next one. A set is never changed; a second reading is a second set.

## 3. Correcting lemmas and forms

```sh
gtrdh reading queue 1 > check.tsv             # frequent and doubtful words first
gtrdh reading apply 1 check.tsv
```

Open the table in a spreadsheet program. Write `ok` or `changed` under `decision`, and correct lemma, part of speech or features in the row. A row holds for every place with the same form and draft reading; `--each-place` gives one row for each place. The draft is kept, each change is stored with your name, and later analyses use the corrected set.

## 4. The register of characters

```sh
gtrdh analyse names --corpus my-corpus --disputed 1      # words that may be names; the corpus shows what is common elsewhere
gtrdh cast template 1 > cast.yaml
gtrdh cast add 1 cast.yaml
gtrdh analyse characters --documents 1
gtrdh analyse kinship --documents 1                       # passages that may state a family relation
```

```yaml
characters:
  - name: ანზორა
    forms: [ანზორ, ანზორა ჩერბიჟ]
    role: ელისოს მამა
  - name: ელისო
relations:
  - {from: ანზორა, to: ელისო, type: family, detail: მამა, passage: "ელისო, რომლის მამაც ანზორა ჩერბიჟ", certainty: certain, during: II თავი}
```

- Write names in the nominative. Endings are found by rule: ელისომ, ელისოს, ანზორმა.
- `titles` are words such as მეფე that always mean this person in this text. If two persons share a title or name, give it to both. Their common places then stay open and are counted for nobody.
- Every relation needs a type and a passage. Contradicting relations may stand side by side. `gtrdh cast relations 1` lists them, `gtrdh cast review 3 confirmed` records your decision.
- Enter a corrected register as often as you like. Old results keep the register they were made with.

## 5. Network

```sh
gtrdh analyse network --documents 1
gtrdh analyse network --documents 1 --set together=set:7,paragraphs --set min_mentions=5
```

"Together" is counted for two definitions at once, by default paragraphs and stretches of 100 words. For each pair you see the joint units, the number expected by chance, and the share of shifts of one person along the text that give as many. For each person: ties, strength, betweenness, and the range of ranks when units are drawn again. `over_time` shows how a pair comes and goes through the chapters.

Before you use it: if the two definitions give another order, the order is not a result. With few characters read the table and leave the graph.

## 6. An interpretation with its grounds

```yaml
statement: მესამე თავიდან ელისო იშვიათად დგას ვაჟიას გვერდით
kind: inference                       # inference, measurement or annotation
category: computational_measurement   # what carries it
limitations: ნაცვალსახელები დათვლილი არ არის
alternatives: მთხრობელი სახელის ნაცვლად "ქალს" წერს
evidence:
  - {run: 14, result: over_time}
  - {document: 1, from: "ელისოს გაგიჟებით უყვარდა", to: "ვაჟია", stance: context}
```

```sh
gtrdh claim add claim.yaml
gtrdh claim show 2
gtrdh claim review 2 confirmed --note "ადგილები წავიკითხე"
```

A claim needs evidence, limits and another possible explanation. It stays "proposed" until a person reviews it. If a language model wrote it, add `ai: {model: ..., provider: ..., external: true, prompt: ...}`; it is then marked as such, and refused if the rights record does not let the text leave.
