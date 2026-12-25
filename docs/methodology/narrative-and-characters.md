# How far narrative and character analysis can be trusted

Measured on 25 December 2026. The texts were 175 works uploaded by the project owner and seven treebank files; neither is in this repository. The checks by reading were made by the program's author, a language model, not by an independent person. They show errors; they do not prove quality.

## Direct speech

Signs: quotation marks of all kinds, a dash at the start of a paragraph or after a clause with a verb of speech, and the particle -ო after a colon.

| Text | Sign | Passages | Share of words |
|---|---|---|---|
| Martyrdom of Shushanik | quotation marks | 105 | 34% |
| Eliso | dash | 169 | 27% |
| Amirandarejaniani | particle | 842 | 18% |
| The Knight in the Panther's Skin | quotation marks | 866 | 30%, too low: 251 passages have no closing mark |

Paragraphs of about 40 works were read with the found passages marked. The errors left after correction: the narrator's words are taken for speech if they follow without a dash or without a verb of speech ("- და ფეფენა ავადმყოფთან მივიდა"); a quoted letter or verse counts as speech; speech that runs over a page break is lost. Unmarked, indirect and free indirect speech is not found.

## Who speaks

A speaker is named only if the register has the person and the reporting clause names them. The ergative acts in the aorist, the nominative in the present and imperfect; in Old and Middle Georgian a name may act without an ending (ჰრქუა შუშანიკ).

Of 82 speakers given in three texts, 80 were right in our reading. The price is silence: Eliso has a named speaker beside 22 of 163 turns, Samanishvili's Stepmother beside 175 of 590, Shushanik beside 38 of 105. The alternation of turns was not used to fill the gaps, because a third voice would make every later turn wrong.

## Proposed borders

47 works by 14 authors have chapter headings. The weights were learned without the author under test (`validation/chapter_borders.py`, results for every work in `validation/results/`).

| Method | Chapters found | Proposals right | Window difference (0 is best) |
|---|---|---|---|
| signals, number of chapters known | 31% | 31% | 0.38 |
| signals, number unknown | 38% | 31% | 0.48 |
| equal lengths | 5% | 5% | 0.49 |
| random paragraphs | 4% | 4% | 0.49 |

So two of three proposals miss. When the number is not known, the whole division is hardly better than equal lengths, though single proposals are. The idea of comparing the vocabulary on both sides of a gap comes from TextTiling (Hearst 1997, `nar-hearst-1997` in the bibliography); the other signals and the weights are ours. Nearly all works are new prose. A chapter is also only one kind of unit: nothing here says that scenes are found.

## Names

Georgian has no capital letters. Candidates are words that act and are rare in other texts.

| Treebank | Names with 3 or more places | Found | Names among the first 30 candidates |
|---|---|---|---|
| GNC, test | 40 | 23 | 20 |
| GNC, train | 20 | 13 | 9 |
| Old Georgian OGLauRo | 38 | 14 | 13 |
| Old Georgian GLC, test | 25 | 6 | 3 |
| Old Georgian GLC, train | 20 | 7 | 8 |

Missed are above all biblical names, which occur in every comparison corpus, and places, which seldom act. A treebank mixes pieces of many texts, so a single story does better: all main characters of the three texts above stood in the list. That is why the list fills a register for a person and is never used directly.

## Mentions and networks

- Pronouns, omitted subjects and words such as "the girl" are not resolved. No tested tool or data for Georgian coreference was found. All counts are lower limits, and unequal ones: a narrator may prefer the name for one person and the pronoun for another.
- A form shared by two persons is counted for neither.
- Chance is measured by sliding one person's places along the text, which keeps their clustering. One long scene is therefore one observation.
- Ranks are drawn again over units. Neighbouring units are not independent, so the ranges are too narrow.
- Groups come with the modularity reached when everybody's places are slid at random. A first version shuffled ties instead; it called every network with one main person meaningless and was replaced. In Samanishvili's Stepmother the three groups match the home and the two journeys of the hero, yet 49 percent of the slid texts give groups as clear, so the program tells the reader not to interpret them.
- In Eliso the order of three main characters turns round between paragraphs and stretches of 100 words (rank correlation -0.5). In Samanishvili's Stepmother it holds (0.97).

## Not done, and why

| Feature of the specification | Why not | What is there instead | What it would need |
|---|---|---|---|
| automatic narrator, focalization, levels, reliability | no Georgian data; hard even for trained people | schemes for readers, comparison of two readers | texts marked by two people |
| automatic analepsis and prolepsis | cue words do not decide it | places with words of remembering and time | the same |
| free indirect speech | no sign in the text | a label for readers | the same |
| automatic events | Old Georgian syntax is not reliable enough | a label for readers | corrected syntax |
| pronouns and coreference | no tested tool or data for Georgian | titles in the register, open mentions | an annotated corpus |
| automatic kinds of relations | being together says nothing about the kind | passages with kinship words; relations entered with evidence | marked relations |
| complete grammar of old texts | drafts are 68 to 83 percent right for lemmas | partial analysis with counts of the unknown, correction by hand | hours of a specialist |
