# How TEI and EpiDoc become text

The TEI file is kept unchanged. Up to two text layers are written from it. The diplomatic layer shows what stands in the witness. The corrected layer shows the text as the editor reads it, and exists only if it differs.

| Element | Diplomatic | Corrected |
|---|---|---|
| `orig`, `sic`, `del`, `surplus`, `am` | text | left out |
| `ex`, `supplied`, `corr`, `reg` | left out | text |
| `abbr`, `unclear`, `add`, `w`, names | text | text |
| `gap`, `note`, `rdg` | a mark without text | a mark without text |

- Every mark keeps its attributes and its position, so `unclear` letters can be found again.
- `lb` starts a new line, also with `break="no"`; the attribute is kept with the mark.
- In EpiDoc only the part with `type="edition"` is text. Translation, commentary and bibliography stay in the source file and the import says so.
- In a file with an apparatus, `--section SIGN` reads one witness. Without it the lemma is read, and places without a lemma are reported.
- Unknown elements are read as text and listed as a problem.
- Header information is shown as a hint. It becomes metadata only when a person enters it with a source.
- Each stretch of the corrected layer is tied to the diplomatic one as copied, added, left out or replaced by the editor. The database checks that copied stretches are identical.

These rules are a choice. An edition that uses `add` or `del` for something else than the scribe's own work needs its own rules.

## Test on real files

On 25 December 2026, 501 inscriptions of the Epigraphic Corpus of Georgia (CC BY-NC-SA 3.0, not included here) were imported without a refusal. 396 have a corrected layer and 12 have no text. The first attempt stopped at one file: the end of a line had been trimmed in one layer and not in the other, and the database refused the alignment. The cause was fixed and has its own test.

Whether the two layers match the reading of an epigraphist was not checked by a person.
