# Four pilot pages

Trial pages of the interactive publication: characters (`network`), style (`style`), historical vocabulary (`words`), shared passages (`reuse`). `core.js` and `core.css` are shared; each page has its own composition.

1. `python export.py data` reads the gtrdh database (name in the script) and writes one JSON file per page. The run numbers at the top of the script belong to one database.
2. `sh build.sh` puts the shared files, the letters and the data beside each page.
3. `python -m http.server 8899` in this folder, then `node check.js [page]` opens every page at six sizes, presses, scrolls and types, and reports what failed. Screenshots go to `$SHOTS`.

The exported data quotes private texts. It is ignored by git and must not be committed.

The letters are FiraGO, reduced to Georgian and Latin, under the SIL Open Font License (`fonts/OFL.txt`).
