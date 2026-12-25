# Investigate historical vocabulary and grammar

## Can be done now

- `gtrdh concordance WORD --documents ID --any-spelling` finds old spellings of one word (`სიტყჳსა`, `სიტყვისა`); `--starts-with` finds forms with the same beginning
- `gtrdh analyse word --corpus NAME --set word=WORD --set any_spelling=true`: count per text, first and last place, written forms, readings
- `gtrdh analyse collocates --corpus NAME --set word=WORD`: neighbours, with raw counts
- draft lemmas with `gtrdh annotate ID --forms FILE --convention NAME`; words marked `guessed` are wrong four to five times in ten
- search in GLC or GNC by hand in the browser; note query, date and hits for each corpus separately

## Needs a module that does not exist yet

Search by grammar, curves over time with intervals, meanings.

## Steps

1. Search in the original layer first. The search with any spelling also joins words that only look alike; read the hits.
2. Name the word or form, its spellings, its inflected shapes and look-alikes. Spelling differs by period and by editor.
3. State the period division and its source.
4. Collect examples: passage, place, work, date of the work, date of the manuscript, edition, translation or not.
5. Sort by date of the witness as well. A form in a thirteenth-century copy of a fifth-century work proves the thirteenth century, and the fifth only with argument.
6. Group meanings with two or more examples each. Give the examples that fit no group.
7. Check the model language of translations before calling something Georgian development.
8. Count only with the number of words searched per period. No example in a small sample is not absence.
9. For meanings use a dictionary that you opened. If none is at hand, say that the meaning is your reading.

Read: [Georgian linguistics](../references/georgian-linguistics.md), [corpus resources](../references/corpus-resources.md).

## Stop and ask a person

- the meaning decides the argument and no dictionary was consulted
- an etymology is asked for: that needs literature
- the form may be an editor's correction

## Report

Form and variants; table of examples with two dates; grouping; counts with sample sizes; gaps; which corpora were searched and when.
