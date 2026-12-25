# Analyze a single text

Use for one work, one chapter or one poem. If the question is about its place among other texts, go to [compare texts](compare-texts.md).

## Can be done now

- `gtrdh inspect FILE`, `gtrdh import FILE --record YAML`, `gtrdh show ID`
- `gtrdh tokenize ID --period new`, then `gtrdh analyse words --documents ID` for frequency and dispersion, `gtrdh analyse lexis --documents ID` for vocabulary, word and sentence length and punctuation
- `gtrdh analyse phrases --documents ID` for repeated phrases, `gtrdh concordance WORD --documents ID` for passages
- one chapter alone: `--set division=3`, if the file marks chapters
- `gtrdh analyse speech --documents ID` and `gtrdh analyse narrative --documents ID` for direct speech and a map by chapters; for structure and characters go to their workflows
- close reading with exact places through `gtrdh text ID --start N --end M`
- for verse: syllables and word breaks counted by a short script that is shown

## Needs a module that does not exist yet

Metre of verse, syntax, scenes and point of view: read these yourself. Lemmas and grammar exist as drafts from `gtrdh annotate`; for Old and Middle Georgian correct them first with `gtrdh reading queue ID`.

## Steps

1. Describe the text: work, version, witness, edition, date of each, genre, rights. Mark what is unknown.
2. Read the whole text if it fits. If not, say which parts were read. Do not describe unread parts.
3. Choose two or three aspects that the question needs. Say why these, and which were left out.
4. For each aspect name the rule, collect all instances and not only fitting ones, and give places.
5. Separate what stands there (A), what was counted (B) and what you propose (E).
6. Look for passages that speak against your reading and show them.
7. Relate the finding to genre and period only with a source or a comparison text.

A single text cannot show that something is typical of an author, a school or a century. Offer the comparison that would show it.

Read: [Georgian linguistics](../references/georgian-linguistics.md), then narratology or versification as needed.

## Stop and ask a person

- the edition or source is unknown and the question is historical
- a passage can be read in two ways and the result depends on it
- the rights are unclear

## Report

Text and edition; question; aspects and rules; findings with places; counter-examples; what a comparison would add.
