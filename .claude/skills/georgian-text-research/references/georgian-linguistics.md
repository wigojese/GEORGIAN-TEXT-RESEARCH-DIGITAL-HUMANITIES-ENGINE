# Georgian linguistics for text work

## Periods

Old, Middle, New and Modern Georgian are working labels, and the borders differ between authors. State whose division you use. For Old Georgian translated literature one overview gives three stages, pre-Athonite, Athonite and Hellenophile, and calls the divisions conventional [@geo-aleksidze-2021, abstract].

Three dates belong to an old text: composition, the manuscript used, the edition used. Spelling and forms may belong to any of them. Never read the language of a late copy as the language of the author without argument.

Later examples mixed into the evidence have led descriptions of Old Georgian grammar astray before [@geo-suffix-2022, abstract]. Keep attestations separate by period and genre.

## Scripts

| Script | Unicode | Trap |
|---|---|---|
| Asomtavruli | 10A0-10C5 | Python `lower()` turns it into Nuskhuri |
| Nuskhuri | 2D00-2D25 | many tools drop it or call it unknown |
| Mkhedruli | 10D0-10FF | Python `upper()` turns it into Mtavruli |
| Mtavruli | 1C90-1CBF | capital style, not another alphabet of old texts |

Never change case. For tools that know only Mkhedruli, add a transliterated layer and keep the original. The default tokenizer of the R package `stylo` leaves out Nuskhuri and Mtavruli, by our reading of its source code and a simulation, not by running it [@sty-stylo-0771].

Letters such as ჱ, ჲ, ჳ, ჴ and ჵ carry historical information. Do not "correct" them. Georgian typed with old fonts looks like Latin nonsense: see `docs/methodology/legacy-encoding.md`.

## What a word is

- A written word can hold two syntactic words: ამისთჳსცა is ამის + თჳსცა. In four treebank test files with 39,189 written words we found 2,239 such words.
- Postpositions may be separate tokens or endings, depending on the scheme [@geo-hardie-2024, abstract]. Name the scheme.
- The two modern Georgian UD treebanks choose different dictionary forms for verbs, so lemma counts from them cannot be added [@geo-ud-glc] [@geo-ud-gnc].

## Automatic analysis

Our own test (24 December 2026), percent correct with given word borders:

| Text | Lemma | Part of speech | Syntax (LAS) |
|---|---|---|---|
| Modern | 88 to 95 | 92 to 97 | 78 to 80 |
| Middle | 70 | 80 | 48 |
| Old | 64 to 68 | 72 to 75 | 28 to 37 |

No model in this table was trained on Old Georgian. `gtrdh annotate ID --forms FILE --convention NAME` looks words up in Old Georgian treebanks instead: on two Old Georgian test files 79 to 83 percent of lemmas and 78 to 80 percent of parts of speech were right, on the Middle Georgian one 68 and 63. Words found in the treebank were right in about 95 percent, guessed ones in about 62 on one file and less on others. Our rules for words agree with the treebanks in more than 99 percent; for sentences in 91 to 98, but only 60 where the treebank follows Bible verses. The analyser on the GNC website handled a tested Old Georgian sentence best, but it leaves several readings per word and is not ours to run in bulk. Automatic analysis of Old and Middle Georgian is a draft for a person to correct, never a basis for counts. For translations into Georgian, ask which language they were made from; Greek, Armenian and others are possible, and the model language can explain syntax.

A targeted test of language models on Georgian case marking exists for the modern language [@geo-gallagher-2026]. Do not trust a language model, yourself included, on Old Georgian forms without a dictionary or an attested parallel.

## Sample sizes

Old Georgian material that is open and annotated is about 45,000 words, much of it biblical or translated [@geo-ud-oge-glc] [@geo-ud-oge-oglauro]. Middle Georgian has about 6,400 [@geo-ud-oge-midglauro]. "Does not occur" in such a sample means little.
