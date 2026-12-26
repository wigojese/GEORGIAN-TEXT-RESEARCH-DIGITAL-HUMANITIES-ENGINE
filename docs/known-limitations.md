# Known limitations

State of version 0.14.0. The figures behind these lines are in [scientific-validation.md](methodology/scientific-validation.md) and the pages named there.

## The weightiest

1. **No specialist has checked a sample.** Whether shared passages, speakers and borders are judged well was so far read only by the language model that wrote the program.
2. **Nobody but its makers has used it.** The interface ran in one browser (Chromium) on Linux. Windows, macOS, other browsers and screen readers were not tried.
3. **Lemmas and grammar of old texts are drafts.** One in five words of Old Georgian and three in ten of Middle Georgian get a wrong lemma at first. Count forms, or correct first.
4. **Nothing is measured for the nineteenth century** in words, sentences and lemmas, because no annotated text was found.
5. **Attribution was tested on prose of about 1860 to 1930.** For verse and old prose first figures are weak under 5,000 words, and across genres it fails. Forgery, imitation and joint work were not tested.
6. **Editions of the uploaded texts are unknown**, and five of the files hold passages twice.

## By part

| Part | Limit |
|---|---|
| Import | no scanned pages (OCR); of the old fonts only AcadNusx is decoded; tables and footnotes of PDF files may stand in the wrong place |
| Sentences | in texts made from PDF a page border can cut a sentence; in old texts the full stop is the editor's |
| Direct speech | only by signs; letters and quoted verse count as speech; a missing closing mark loses the passage |
| Speakers | named only where the clause names them: beside one turn in seven in *Eliso* |
| Characters | pronouns and omitted subjects are not resolved, so all counts are too low, and unequally |
| Names | biblical names and places are mostly missed; common words such as რო stand among the candidates |
| Borders | two of three proposals miss the author's chapters; scenes are not claimed |
| Networks | say who stands together, not what they are to each other; p-values are not corrected for many pairs |
| Key words | with fewer than ten texts on a side only large differences are found |
| Topics | change with their number; no names |
| Shared passages | free retelling, translation and motifs without shared words are not found; the direction of a borrowing is not decided |
| Witnesses | no family tree; classes of variants go by letters |
| Map | points without borders, places entered by hand |
| Interface | one person, one computer, no accounts |
| Size | tried with 1,000 texts and 5 million words; see time and memory in the validation |

## Asked for and not built

| Feature | Why not now | What is missing | Instead | Deferred? |
|---|---|---|---|---|
| Feet, stress, enjambment, metres other than shairi | high and low shairi are called by word borders ([verse](methodology/verse.md), experimental); beyond that schools disagree and stress is not written | verses marked by a specialist | references in the skill, reading by a person | yes, a good next step |
| Full syntax of old texts | parsers trained on modern texts reach 27-37% | a larger corrected treebank, a graphics card | parts of speech as drafts | yes |
| Search by meaning, comparison across languages | tested, too weak | a model that knows older Georgian; aligned translations | shared wording, links by hand | yes |
| Change of meaning over time | too little dated text for each century | a dated, licensed corpus of some million words | concordance and neighbours by period | yes |
| Emotion, ideology, gender, hierarchy as automatic scores | no tested word lists or marked texts in Georgian | lists and marks by specialists | own word lists (`themes`), own schemes for marks | until such lists exist |
| Narrator, levels, time order, irony | decided by reading | texts marked by two people | schemes and comparison of two readers | yes |
| Pronouns | no tool, no data for Georgian | an annotated corpus | titles in the register | yes |
| Recognition of manuscript pages | no tested model for these scripts; no images here | images with permission, a model with measured errors | IIIF addresses and page references | yes |
| Family tree of witnesses | shared readings do not prove descent | many judged variants | agreement table, judgements | yes |
| Direct access to GLC and GNC | search only, no download, no API found | agreements with both teams | quote a search with its address and date | depends on them |
| Several users, server | not needed for one researcher | accounts, rights, upkeep | one database for each person | until asked |

What each of these would need in more detail stands in the "Not done, and why" tables of the methodology pages.

## Views and stories

- Tried in Chromium at six sizes, not on real phones, in Safari or Firefox, or with a screen reader.
- Groups of characters and pairs of words in a view are the proposal of whoever made the view. The program does not know them.
- The grounds of the groups in the view `falls` are places on the page, not on a map.
- Tried in Chromium only: six sizes, keys, touch emulation, 400% zoom, axe-core 4.14. Real phones, Safari, Firefox and screen readers were not tried.
- The check of a proposal finds foreign numbers and quotations. It does not see numbers written as words and does not judge whether an interpretation is right.
- A language model is used only through a brief that a person copies. The brief has no passages, so a model cannot write about wording.
- `map` keeps only a part of the differences between texts; the form states which part.
- Differences between periods can come from genre: the older texts at hand are almost all religious prose.
