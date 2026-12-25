# Compare literary periods

## Can be done now

- a frozen corpus with labels `period`, `author`, `genre`, `edition`
- `gtrdh analyse keywords --corpus NAME --set label=period --set target=old --set one_vote_per=author`: one vote per author, so that no author carries a period
- `gtrdh analyse style --corpus NAME --set label=period`: does the grouping by period appear without being told?
- say whether the comparison is possible with accessible texts

## Needs a module that does not exist yet

Trends over time with intervals. Spelling would dominate a comparison of Old with Modern Georgian; there is no tested layer that removes it.

## Steps

1. Take the period division from a named source, or define it by years. Do not take it for granted.
2. Build a table of texts by period and genre. Empty cells decide what can be asked. Old Georgian is mostly church literature and modern prose is not, so an open comparison finds genre.
3. Compare within one genre, or show the effect of genre separately.
4. Balance: similar number of texts and authors per period, equal samples, no author carrying a period.
5. Remove spelling: compare on the same normalized layer, or on features spelling does not touch.
6. Show the spread within a period next to the difference between periods.
7. Place single texts on the time axis before grouping. The border should come out of the data or be named as an assumption.

Read: [research methodology](../references/research-methodology.md), [statistical methods](../references/statistical-methods.md).

## Stop and ask a person

- a cell of the table has one or two texts
- dates of works are disputed and the result depends on them

## Report

Division and source; table of texts; matching; results with spread; effect of genre; what the missing texts could change.
