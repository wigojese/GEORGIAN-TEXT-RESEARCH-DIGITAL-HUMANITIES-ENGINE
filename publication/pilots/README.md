# Four pilot pages, second design

Trial pages of the interactive publication. `core.js` and `base.css` are shared; each page has its own composition.

- `network`: lines fall from a ruler of the 65 chapters to the characters on a schematic map.
- `style`: each text is a cloud of polygons, one polygon per word.
- `words`: four thick arcs, one per period, old word to the left and new word to the right.
- `reuse`: the stanzas themselves, with the words other authors repeated in colour.

1. `python export.py data` reads the gtrdh database (name in the script) and writes one JSON file per page. The run numbers at the top of the script belong to one database.
2. Put `d3.min.js` (version 7.9.0, ISC licence) in this folder, then `sh build.sh` copies the shared files and the data beside each page.
3. `python -m http.server 8898` in this folder, then `node check.js [page]` opens every page at six sizes, presses, scrolls and types, and reports what failed.

The exported data quotes private texts. It is ignored by git and must not be committed.

Letters come from Google Fonts: Google Sans, Noto Serif Georgian and Noto Sans Georgian. Which country a character belongs to, and which words form a pair, are proposals that a specialist should check.
