# Stylometry

## What it measures

Delta compares how often texts use the most frequent words. Mathematically it is a nearest-neighbour method with a scaled Manhattan distance, and it assumes that words are independent, that spread is alike for all authors, and that texts are of one variety [@sty-argamon-2008]. It measures likeness, not authorship. There is no "stylistic fingerprint", only probability [@dig-herrmann-2023].

## Before any distance

| Check | Why |
|---|---|
| same genre and form | register alone may explain authorship results [@sty-grieve-2023, abstract]; an older study cited in [@dig-schoch-2023] found that word length follows verse or prose as much as the author |
| same period, spelling, edition practice | otherwise you measure editors |
| length | texts under 1,000 words were dropped in a study of medieval hagiography [@sty-camps-2020]; no Georgian minimum is known |
| translation | Delta usually finds the original author, not the translator [@sty-rybicki-2012, abstract] |
| several known texts per candidate | one text shows a text, not an author |
| unknown candidates | the true author may not be in the set [@sty-koppel-2009, abstract] |

## Doing it

1. Choose features that do not follow the topic: function words, character sequences. Pronouns were dropped in a classic study because they follow narration [@sty-binongo-2003].
2. Run several feature sets side by side. Do not merge them.
3. Test on texts whose author is known, leaving whole texts out, never random pieces.
4. Vary the number of features and the text length. Report all results, not the best.
5. Use a second distance as a check.
6. Add authors who cannot have written it. With a closed set, a third author can land on the wrong side [@sty-binongo-2003].

The study closest to Old Georgian hagiography worked on one medieval French manuscript read by machine. It kept the output of every step and compared character triples, function words and words with lemmas; at the end of the chain lemma frequencies differed from the correct ones by 28 percent overall, by 9 percent for function words [@sty-camps-2020].

Language matters: performance varied between corpora of different languages and with corpus make-up [@sty-schoch-2024]. We found no published test of Delta on Georgian. That means not found by us; it is not proof that none exists.

## Our own test on Georgian

25 December 2026: 108 stories by 11 authors, about 1880 to 1930, from Georgian Wikisource, edition not named. Full tables: `docs/methodology/analysis-validation.md`.

- Nearest author right with Cosine Delta: 85 to 97 percent for whole texts, 81 to 94 for 2,000 words, 63 to 83 for 1,000, depending on the features.
- With the true author taken out, the usual impostors score alone still named somebody in 14 to 79 percent of the trials. `gtrdh analyse authorship` therefore also limits the distance and tests both cases on the corpus at hand.
- Our distances equal those of `stylo` 0.7.71 on the same table.

This says nothing about Old or Middle Georgian, verse, or translations.

## What may be said

"Consistent with candidate A among those tested", "inconsistent with all", or "undecided". A distance is not a probability. "The author is A" is never a result of stylometry alone.
