# Contributing

1. Write the test first and see it fail. `pytest` runs what needs no database; `GTRDH_TEST_DSN="dbname=postgres" pytest` runs everything and creates its own temporary database.
2. Do not change a migration that was applied. Add a new numbered file in `migrations/`.
3. Never put these in the repository: texts under copyright, manuscript images, unpublished texts, keys, database dumps. Open samples go to `data/sample/` with a rights record. Run `gtrdh guard` before the first push.
4. Cite a work only if you read the part you cite. Its entry in `docs/bibliography/gtr-dh.bib` says how much was read.
5. A method gets the label "tested" or "validated" only with stored results for that period of the language.
6. A design change needs an entry in `docs/decisions/decision-records.md`.
7. Never apply `lower()` or `upper()` to Georgian. They change Asomtavruli into Nuskhuri and Mkhedruli into Mtavruli.
