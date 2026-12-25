# When may a method be trusted?

| Label | Needs |
|---|---|
| experimental | it runs |
| tested | known-answer problems on Georgian text of that period, results stored |
| validated | a separate test set nobody tuned on, more than one kind of text, limits written down, a specialist's review |

A label holds for one period and one kind of text. Good results on modern Georgian say nothing about the tenth century.

The program prints the label of each analysis with `gtrdh methods`. Counting is tested against values worked out by hand. `style` is tested on stories of 1880 to 1930 only. `authorship` and `rolling` are experimental. Nothing is validated in the sense of this table yet.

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
