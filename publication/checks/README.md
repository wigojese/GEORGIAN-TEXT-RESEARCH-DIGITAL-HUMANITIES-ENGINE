# Checks in a browser

Scripts for Playwright that press, scroll and measure. They need a database with runs, so they are not part of the test suite; the run numbers in them belong to the machine they were written on.

- `engine.js`: an exported story and four exported views at `http://localhost:8899/{story,views}/`: six sizes, keys, passages, scrolling, reduced motion
- `app-sizes.js 1440x900 390x844`: every section of the interface at the given sizes: overflow, letters under 12 px, script errors
- `app-flow.js`: from a run to a view, a saved version, a story, and into the text
