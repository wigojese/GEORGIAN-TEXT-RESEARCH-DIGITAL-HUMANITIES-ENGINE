# When may a method be trusted?

| Label | Needs |
|---|---|
| experimental | it runs |
| tested | known-answer problems on Georgian text of that period, results stored |
| validated | a separate test set nobody tuned on, more than one kind of text, limits written down, a specialist's review |

A label holds for one period and one kind of text. Good results on modern Georgian say nothing about the tenth century.

The program prints the label of each analysis with `gtrdh methods`. Counting is tested against values worked out by hand. `style` is tested on stories of 1880 to 1930 only. `authorship` and `rolling` are experimental. Nothing is validated in the sense of this table yet: no specialist has reviewed a sample.

## What was measured

Quote these limits when they bear on an answer. Details: `docs/methodology/scientific-validation.md`.

- `authorship`, 28 unseen works of prose from about 1860 to 1930: right author named in about half of the cases, a wrong one in none of 24, a name for a stranger in at most 1 of 28. Verse and old prose under 5,000 words, and prose against verse: do not rely on it.
- `keywords`: 1 to 4 false alarms in 100 trials. With seven texts on a side a word twice as frequent is mostly missed, so "not significant" means "not known".
- `reuse`: about one passage in fifty can come from vocabulary alone. Read it before you call it a quotation.
- Lemmas, first reading: Old 79 to 83 percent, Middle 71, Modern 83 to 93. Nothing measured for the nineteenth century.
- In texts converted from PDF about 5 percent of the sentence ends are line breaks without an end mark.

## Known-answer problems

- attribution: texts whose author is certain, one left out at a time
- text reuse: passages planted by hand
- networks: the same characters with their places slid along the text at random
- statistics: a table computed by hand
- topics: two clearly different sets of texts mixed together

## Splitting

Split by whole text, better by author. Never put pieces of one text on both sides. Open the test set once.

## People

- Two people annotate the same sample independently. Report agreement with the measure's name.
- If people do not agree, a program cannot be right. Improve the definition first.
- Record the review: who, when, what was seen, and the verdict (confirmed, rejected, revised).

## Models

Ask of each model what it was trained on, on which period it was tested, with which score, and its licence. Model cards were proposed for this [@dig-mitchell-2019, abstract]. Neural classifiers tend to be overconfident [@sty-guo-2017, abstract], so do not read their scores as probabilities.

## Language models

What you propose yourself is kind E. Check every quotation against the text by position. Ask for the same judgement again with the order of texts changed; if it flips, report it as undecided. Do not take agreement between two runs of the same model as two witnesses.
