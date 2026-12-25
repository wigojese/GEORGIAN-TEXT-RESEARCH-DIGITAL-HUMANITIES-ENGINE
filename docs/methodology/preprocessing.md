# Normalization, words, sentences, readings

Measured on 25 December 2026. The treebank files are Universal Dependencies treebanks and are not in this repository.

## Normalization

A profile is a list of named rules. Its result is a new layer. For every changed place the database keeps the position in the source and the rule, so nothing is lost and any difference can be shown.

| Profile | Layer | Changes |
|---|---|---|
| `clean` | normalized | Unicode NFC, soft hyphens at line ends, invisible characters, runs of spaces |
| `historical-letters` | normalized | the same, and Asomtavruli, Nuskhuri and Mtavruli to Mkhedruli, letter by letter |
| `modern` | normalized | the same, and one form of quotation marks, dashes and dots |
| `old-search` | analytical | the same, and ჳ, ჱ, ჲ, ჴ, ჵ and უ before a vowel to one spelling |

`old-search` joins words that are spelled alike by chance: უ before a vowel is not always ვ. It finds candidates; a person decides.

Your own profile:

```yaml
name: my-edition
version: "1"
purpose: what it is for
stages: [old]
layer: analytical            # normalized keeps the spelling, analytical does not
rules:
  - nfc                      # a built-in rule
  - {id: psalm-sign, find: "~", replace: "", note: "sign used by the typist"}
```

## Words and sentences

Own rules for Old and Middle Georgian and for New and Modern Georgian. They were adjusted on the training and development files only. F1 on the test files, which were opened once:

| Test file | Words | Sentences | Note |
|---|---|---|---|
| Old, GLC | 0.995 | 0.975 | most errors are verse numbers written as ა(1) |
| Old, OGLauRo | 1.000 | 0.603 | its unit is the Bible verse, which often has no full stop |
| Middle, MidGLauRo | 1.000 | 0.914 | |
| Modern, GLC | 0.998 | 0.975 | |
| Modern, GNC | 1.000 | 0.946 | endings that the treebank splits off were joined first |

There is no open gold file for the nineteenth century. In old texts the full stop is the editor's, so sentence length measures the edition.

## Readings from attested forms

The analyser looks a word up in the named treebanks and offers the readings found there, the most frequent first. For an unknown word it guesses from the ending, marks the guess, and always calls the result a draft. Trained on the Old Georgian GLC training and development files without the 376 sentences their authors mark as automatic drafts (10,297 words). Word borders were given; punctuation counts. No test sentence occurs in the training files, except 11 of 477 in Modern GLC.

| Test file | Lemma % | Part of speech % |
|---|---|---|
| Old, GLC | 82.7 | 79.9 |
| Old, OGLauRo | 79.3 | 78.3 |
| Middle, from the Old files only | 67.5 | 63.4 |
| Middle, from the Old and the Modern GNC files | 71.3 | 73.2 |
| Modern, GLC (from Modern GLC) | 92.5 | 92.0 |
| Modern, GNC (from Modern GNC) | 82.7 | 82.2 |

On Old GLC the two kinds of reading differ sharply: words found in the treebank have the right lemma in 94.7 percent of cases, guessed ones in 62.2. `--no-guess` leaves unknown words open.

The UDPipe service, whose models were trained on modern texts, reached 67.6 percent of lemmas on Old GLC, 64.2 on OGLauRo, 69.8 on Middle and 94.9 on Modern GLC. So for Old Georgian the attested forms are better, for Middle Georgian they are about equal, for modern text the service is better. We called the service on two open sentences to test the connection. It sends the text to a server in Prague, and the database refuses this unless the rights record allows it.

None of this is good enough to count lemmas in Old or Middle Georgian without correction.

## Left out

- Stanza: its Georgian models need PyTorch 2.8.0, a large dependency, and were trained on modern Georgian. UDPipe covers the same need.
- A finite-state analyser for Old Georgian: the one we know of runs on the GNC website and was not offered for download.
- Correcting readings in the program: planned with the annotation work of Phase 8. The table for corrections exists.
