# Generate a scientific report

## Can be done now

A report in Markdown from what was found, with the origin of the texts from `gtrdh show ID --json` and `gtrdh provenance ID`, and each number with its run: `gtrdh run show RUN` gives method, settings, versions, warnings and limits. `gtrdh run repeat RUN` shows that the numbers come out again. Tables: `--csv FILE`.

## Needs a module that does not exist yet

Reports written from stored runs, charts, export to TEI, GraphML and GeoJSON.

## Steps

1. Collect results already made. A report adds no new claims.
2. Go through each sentence with a claim: kind A to F, evidence, place or source. Delete or weaken what has none.
3. Check every quotation against the text and every number against its output.
4. Check every reference against [citation policy](../references/citation-policy.md).
5. Fill in the sections. Leave none out; if one has nothing to say, write why.
6. Read it once as an opponent. Put the strongest objection into section 12.
7. Hand it over with a list of points a person must confirm. Until then the title says "draft".

## Stop and ask a person

- authors, affiliation, acknowledgements, funding
- quotations beyond what the rights record allows
- where it will be published: some places have rules on the use of language models; the person should check and disclose

## Report

1. Research question
2. Text identification
3. Source and edition
4. Historical and linguistic context
5. Analytical methods
6. Data preprocessing
7. Results
8. Visualizations
9. Evidence
10. Interpretation
11. Limitations
12. Alternative explanations
13. Bibliography
14. Reproducibility information: document numbers and versions, SHA-256 of the files, program version, scripts, date, and which parts a language model proposed
