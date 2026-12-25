# Compare two or more texts

## Can be done now

- compare the records with `gtrdh show ID --json`: same layer, spelling, edition, genre?
- build a corpus with labels for everything in which the texts differ (`gtrdh corpus add NAME ID --label genre=story`) and freeze it
- `gtrdh analyse style --corpus NAME`: distances, tree, groups that survive other settings. Three texts at least
- `gtrdh analyse keywords --corpus NAME --set label=genre --set target=story`: distinctive words, with a test if there are enough texts
- `gtrdh analyse lexis --documents ID ID`: compare `mattr`, not `ttr`, if lengths differ
- equal samples: `--set sample=2000`

## Needs a module that does not exist yet

Comparison of plots. Two versions of one text go to [manuscript comparison](manuscript-comparison.md), themes to `gtrdh analyse themes` with a list of words by a person.

## Steps

1. Say what is compared: works, versions, periods, authors. Say what should differ if the idea is right and what if it is wrong.
2. Fill in a table: date, genre, form, length, edition, spelling, translation or original. Each row where the texts differ is a rival explanation.
3. Bring them to the same layer. If one is normalized and the other is not, stop: the comparison would measure editing.
4. Cut to equal length, or use measures that do not depend on length.
5. Compare. Report similarities as well as differences.
6. Repeat with one choice changed: another sample, another word list. Keep what survives.
7. With two texts, describe only. A test needs groups of texts.

Read: [statistical methods](../references/statistical-methods.md). For a translation and its model, also [textual criticism](../references/textual-criticism.md).

## Stop and ask a person

- the texts differ in genre and period at once, and no third text can separate the two
- it is unclear whether one text is a version of the other

## Report

Table of conditions; measures and why; results on both sides; what survived the repeat; rival explanations; limits.
