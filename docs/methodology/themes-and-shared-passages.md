# Themes, topics and shared passages: how they work and how far to trust them

Measured on 25 December 2026 on 175 works (1.5 million words, 5th to 20th century) from a private collection. The texts are not in this repository; only counts are.

## Four different questions

| Analysis | Question | What it does not say |
|---|---|---|
| `themes` | Where do the words of a list, written by a researcher, stand? | That a theme is present or absent |
| `topics` | Which words keep company in this corpus? | What the theme is. A topic has no name |
| `likeness` | Which stretches have the most similar vocabulary? | That they mean the same |
| `reuse` | Which passages share wording, in order, beyond chance? | Who took from whom |

A theme or motif is an interpretation. The program stores it only as a claim by a person, with passages (`gtrdh claim`).

## Word lists

- A list needs a guideline: how the words were chosen and for which period. Old and new spellings are folded (ჳ, ჲ, ჱ, ჴ, ჵ), but უ before a consonant is kept, so სიკუდილი and სიკვდილი both belong in a list.
- Rates are per 10,000 words. For groups the program gives the median and the mean with an interval over texts, because one long text would decide a pooled rate.
- "Together" is compared with chance by sliding one entry along the text, which keeps clusters.
- With one text the rates are given for each division, and with a register of characters also for each character.

## Topics

NMF on tf-idf weights (default) or LDA. Words are cut to five letters because no lemmatizer for Georgian is good enough; the cut merges some unrelated words. Every topic carries:

- coherence (NPMI) beside the coherence of random words of the same frequency;
- stability: the same words again in five models of four fifths of the stretches;
- the largest share of one author. A topic with 60 percent or more from one author is marked `one author`.

On the whole collection with 12 topics, 7 were weak or belonged mostly to one author. Period spelling and genre make strong topics. Compare periods inside one genre, and try several numbers of topics.

## Shared passages

Two rare words that stand close together in both texts give a seed. Seeds in the same order are chained; the score is the sum of the rarity of the shared words minus gaps. The same search runs on texts with shuffled words. The limit is the lowest score at which chance gives at most one passage in a hundred, and never less than twice the logarithm of the number of words.

**How many planted quotations are found** (`validation/planted_quotations.py`; 8 texts of each period, 25 passages in each cell, changed words replaced, dropped, added or given another ending; a passage counts if half of it is covered):

| Words in the passage | Unchanged | 20% changed | 40% changed |
|---|---|---|---|
| 5 | 69 of 75 | 57 of 75 | 34 of 75 |
| 8 | 74 of 75 | 71 of 75 | 63 of 75 |
| 12 | 75 of 75 | 75 of 75 | 70 of 75 |
| 20 | 75 of 75 | 75 of 75 | 75 of 75 |

Version 2 of the method counts only different words as shared, which cost one passage of these 300. The changes are artificial. A real retelling changes more, above all word order.

**What comes out when there is nothing to find**: with half of the 175 texts written backwards, 55 passages between the two halves remained, against 2,322 in the true texts; 8 against 459 above `shared_expression`. Shuffled words alone gave 4 in 4,716, which is too favourable, because shuffling also breaks up stretches with one subject.

**How many results are real**: Claude read about 70 pairs, 30 of them drawn at random from the weaker results outside `shared_expression`. In all of them the words are shared; most short ones are set phrases, not quotations, and two or three have only loosely the same content. This is not an independent check. A reader who knows the literature should repeat it.

Classes come from length and density only: `exact_quotation`, `near_quotation`, `paraphrase`, `shared_expression` (short, or in four or more texts). They name the wording, not the history. `demonstrable_borrowing` can only be set by a person with a reason.

## Meaning-based search: tested, not offered

A multilingual sentence model (paraphrase-multilingual-MiniLM-L12-v2, run locally, so no text left the computer) was asked to find, for a passage of a 20th-century novel, the matching place in the hagiography that it retells (2,029 windows of 25 words):

| | Right place first | Among the first five |
|---|---|---|
| 36 passages with shared wording: sentence model | 6 | 16 |
| the same: shared words | 35 | 36 |
| 7 passages between them, retold freely: sentence model | 0 | 1 |
| the same: shared words | 1 | 3 |

The first group favours shared words, because it was found by them. The second is fair but small. Random windows had a median similarity of 0.6 in this model, so its number says little. One small model was tried; a larger or Georgian model may do better and can be tested with the same method.

## Not done, and why

| Feature of the specification | Why not | Instead | What it would need |
|---|---|---|---|
| BERTopic and neural topic models | they rest on sentence models like the one above | NMF and LDA | a model shown to work on Georgian of the period |
| dynamic topic models | few dated texts; dates of composition unknown | the same list or topics compared by period | dated works in each decade |
| semantic search, cross-lingual comparison | see the test; no aligned translations here | shared passages; `translation` links by hand | aligned texts |
| MinHash and LSH | 175 works take about 45 seconds without them | direct index of rare pairs | a corpus many times larger |
| automatic names of themes and motifs | an interpretation | lists and claims by a person | not planned |
| motif index numbers (ATU, Thompson) | no licensed list at hand | field `source` in a list | a licensed index |
