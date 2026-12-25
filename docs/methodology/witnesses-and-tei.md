# Witnesses, variants and TEI: how they work and how far to trust them

Measured on 25 December 2026.

## What the comparison does

1. Words are compared by a key without differences of spelling: old letters, უ or ვ before a vowel, doubled letters, hyphens, word division. The readings themselves stay letter by letter.
2. No witness is the base. The two most alike are aligned first, the others are added one by one. Naming the witnesses in another order gives the same places.
3. Rare sequences of words are fixed points. Between them a table finds the best alignment.
4. Neighbouring places are joined if the same witnesses lack words there, or if only the word division differs.
5. A witness that begins later, ends earlier or lacks more than 30 words in a row is not counted as "absent" there. Long gaps have their own table.

Each reading is described against the one that most witnesses have (`reference`). That is a point of reference, not the better reading. With two witnesses it is simply the first one.

| Class | How it is found | Caution |
|---|---|---|
| orthographic | same key | the key joins some real differences, such as შემწე and შეემწე |
| abbreviation | a titlo or ~, and the letters stand in the other word in the same order | an abbreviation without a sign looks lexical |
| morphological | the words share at least half of the shorter one | judged by letters; a slip of the pen lands here too |
| lexical | anything else | an irregular form of the same word lands here |
| word_order | words absent here and present within 40 words | longer moves appear as absent and present |
| absent_here, present_here | | never called omission or addition |
| unclassified | words of up to three letters | |

Punctuation is not compared. The program draws no family tree: shared readings may be independent or original. It counts agreement, and who reads what alone together. Primary and secondary are judgements, stored with a name and a reason; two people may disagree.

## Tests

**Alignment against known truth** (`validation/collation_known_changes.py`): stretches of 200 words from 18 texts, two changed copies each, beside CollateX 2.3.

| Words changed | Pairs | Right pairs found: gtrdh | CollateX | Pairs that are right: gtrdh | CollateX |
|---|---|---|---|---|---|
| 5% | 6,807 | 99.7% | 99.8% | 99.7% | 99.8% |
| 15% | 6,232 | 98.8% | 98.7% | 98.5% | 98.4% |
| 30% | 5,502 | 95.4% | 94.9% | 93.8% | 92.9% |

The two are equally good. CollateX was not made a dependency: it needs a pass of its own for Georgian spelling, and our alignment also handles gaps, fragments and long texts. The changes are artificial.

**Two digital texts of one work.** The Martyrdom of Shushanik from a private file and from a Universal Dependencies treebank: 4,425 joint words, 153 differences of spelling and 76 others, compared in under two seconds. 20 of the 76 are chapter numbers that only one file has. Several others are typing faults of the private file. So this comparison is also a proof-reading tool. Whether each class is right was read by Claude only.

**Round trip of TEI** (`validation/tei_round_trip.py`): 489 inscriptions of the Epigraphic Corpus of Georgia were read, written and read again. 474 give both text layers back letter by letter; in the other 15 one space or line border at a word completed by the editor moves. 453 also keep every mark; the rest differ mostly in the place of a line mark. 487 of the written files follow the schema `tei_all` 4.12.0; two put an editor's addition where the schema does not allow it.

**Apparatus.** Each written file is read back before it is saved. If one witness does not come out word for word, nothing is written. Tests do the same for four witnesses with gaps, a fragment and changed words.

## TEI, what is written

- Header: title, authors with certainty, every metadata statement with its source, rights, manuscript description if holder, shelfmark, date or place are known, parts of the manuscript, how the text was treated.
- Text: divisions, headings, paragraphs, stanzas, verse lines, speeches, page and line borders, notes, gaps, and all editorial marks that came from TEI. Marks that cross are cut and joined by `next` and `prev`.
- Two layers side by side: the witness and the editor (`surplus`, `supplied` and what the source had), or source and normalized text (`orig`, `reg`).
- Characters of a register as `persName` with a list of persons.
- Witnesses by parallel segmentation, with `witStart`, `lacunaStart` and judgements as notes.

White space is not kept letter by letter. The original file is always kept unchanged beside it.

## Not done, and why

| Feature of the specification | Why not | Instead | What it would need |
|---|---|---|---|
| stemma | shared readings do not show descent; needs judged errors | agreement table, judgements | many judged variants, a specialist |
| automatic omission, addition, error | a judgement | `gtrdh variant judge` | not planned |
| recognition of manuscript pages (HTR) | no tested model for these scripts at hand | page references and IIIF addresses in the register | a model with measured errors, images with permission |
| dating by script | script alone does not date | dates as statements with source | not planned |
| alignment with a translation | no aligned texts, no tested tool for Old Georgian | links of class `translation` by hand | aligned texts |
| facsimile and zones in TEI | no images in the project | page references | images |
