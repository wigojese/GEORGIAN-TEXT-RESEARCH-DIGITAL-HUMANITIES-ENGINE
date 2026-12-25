# Investigate authorship

The outcome is one of three: consistent with a candidate among those tested, inconsistent with all, undecided.

## Can be done now

- collect external evidence: attributions in manuscripts, colophons, mentions, the history of the attribution
- record rival attributions side by side: a `disputed` author with one source per statement, through `gtrdh metadata set ID YAML`
- check whether a stylometric study is possible at all (step 3)
- freeze a corpus of certain texts with labels `author`, `work`, `genre`, `period`, `edition`, then `gtrdh analyse style --corpus NAME` to see whether known authors come apart
- `gtrdh analyse authorship --corpus NAME --disputed ID`: tests the known texts first, then the disputed one
- `gtrdh analyse rolling --corpus NAME --disputed ID` when a second hand is suspected inside a text

## Needs a module that does not exist yet

Comparison of grammar and sentence structure, tests on Old and Middle Georgian, verse. Do not replace them with an impression of style.

## Steps

1. State the question: who wrote it, is this part by another hand, or did one person write both?
2. List external evidence, each with date and source. Late attributions often repeat each other; count them once.
3. Check conditions: at least a few thousand words of the disputed text; several certain texts of each candidate in the same genre, form and period; comparable editions; other authors as control. If one is missing, say that the study cannot be done and what would make it possible.
4. Fix features, test and threshold before looking at the disputed text.
5. Test on certain texts first. If known authors are not recognised, stop there and report it.
6. Run several feature sets separately on the disputed text, with the control authors.
7. Ask what else would give the same picture: genre, commissioner, translator, editor, copyist, a school.
8. Put external and internal evidence next to each other. Do not add them into one number.

In the table `checks`, look at `strangers_named` first: how often the method named somebody although the true author was missing. If `usable` is false, that feature set says nothing here. Under about 5,000 words expect "undecided". `evidence` lists the words that decided; open them with `gtrdh concordance WORD --corpus NAME` before you interpret them.

Read: [stylometry](../references/stylometry.md), [scientific validation](../references/scientific-validation.md).

## Stop and ask a person

- somebody wants a yes or a percentage
- a living or recently dead person is involved, or an accusation of plagiarism
- the disputed text survives only in late copies

## Report

External evidence; conditions table; test on known texts; results of all feature sets; rival explanations; one of the three outcomes.
