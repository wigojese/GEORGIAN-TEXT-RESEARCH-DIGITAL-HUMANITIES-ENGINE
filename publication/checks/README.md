# Checks in a browser

Scripts for Playwright that press, scroll and measure. They need a database with runs, so they are not part of the test suite; the run, story and proposal numbers in them belong to the machine they were written on. The program runs at port 8017 with the key `k`, exported stories are served at port 8899 under `characters`, `vocabulary`, `style` and `passages`.

- `engine.js`: an exported story and four exported views (`story`, `views`): six sizes, keys, passages, scrolling, reduced motion
- `story-sizes.js [names]`: every exported story at six sizes, scrolled to the end: overflow, cut, small or overlapping names
- `app-sizes.js 1440x900 390x844`: every section of the interface at the given sizes: overflow, letters under 12 px, script errors
- `app-flow.js`: from a run to a view, a saved version, a story, and into the text
- `app-review.js`: a proposal with two faults: deciding, changing, order, reload, preview, saving, a new version
- `access.js`: 200% and 400% zoom, wider text spacing, forced colours, order and visibility of focus, reduced motion
- `axe.js`: axe-core 4.14.1 (`npm i axe-core@4.14.1`, set its path in `AXE`), WCAG 2.2 A and AA and best practice
- `speed.js`: weight, long tasks, frames while scrolling, shifts of layout, with a phone at a quarter of the speed
- `touch.js`: taps on a column, a cell, a name and a word, and a finger that scrolls over a picture
