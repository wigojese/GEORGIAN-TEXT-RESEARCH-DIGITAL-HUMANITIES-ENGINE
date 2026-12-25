# How far the analyses can be trusted

Measured on 25 December 2026. All results, not a selection, are in `validation/results/`. The scripts are in `validation/`.

## Counting

Dispersion, vocabulary measures, association measures, Zeta and the tests are compared with values worked out by hand or by definition in `tests/unit/test_lexical.py`.

- Word lists give DP and its corrected form next to each frequency.
- Compare vocabularies of texts with different length by `mattr`. The plain type-token ratio and the share of hapax words depend on length.
- `keywords` tests whole texts, not words, by shuffling the group labels, and corrects for the number of words by the largest difference in every shuffle. Several texts of one author have one vote. With fewer than ten texts in a group it warns, and with fewer than five it only describes. How often it errs is in [scientific-validation.md](scientific-validation.md).

## Distances agree with stylo

The five distances were computed on the same tables by our code and by R 4.3.3 with stylo 0.7.71: 108 stories with 200 words and with 2,000 character triples. The largest difference was 6.4e-12, where distances go up to 1,423. A small table with the values of stylo is part of the automatic tests. Eder's Delta follows the weights in that version of stylo, which start at (n+1)/n.

## Known authors

Material: 108 stories of at least 1,000 words by 11 authors from Georgian Wikisource, written about 1880 to 1930. Each text was given to the author of its nearest other text. Features and scales were learned without that text.

Range over seven feature sets, percent of texts given to the right author:

| Words per text | Texts, authors | Cosine Delta | Burrows | Eder | Quadratic | Manhattan |
|---|---|---|---|---|---|---|
| all | 108, 11 | 85-97 | 82-97 | 81-95 | 58-86 | 82-94 |
| 5,000 | 37, 8 | 89-100 | 86-100 | 89-97 | 86-97 | 86-95 |
| 2,000 | 72, 10 | 81-94 | 62-85 | 67-90 | 72-79 | 67-93 |
| 1,000 | 108, 11 | 63-83 | 54-80 | 55-79 | 48-73 | 61-85 |

The most frequent author has about a quarter of the texts. In all 140 trials the result was better than with shuffled labels (p = 0.001, the smallest value 999 shuffles can give). In clusters with average linkage only Cosine Delta gave groups close to the authors when the texts had unequal length. These are the reasons for the defaults.

## Naming an author is a harder question

Somebody is always nearest, also when the true author is missing. The first version of the check used the usual scores of the impostors method alone. It named a wrong author in 14 to 79 percent of the trials in which the true author had been taken out.

The present version sets two limits, for the score and for the distance, on the known texts of the same corpus. Every known text is tried with and without its author, and limits that name a wrong author in more than 5 percent of either are not used. Rates on authors who took no part in setting the limits, range over four feature sets and two distances, percent:

| Words per text | Right author named | Wrong author named | Stranger given a name |
|---|---|---|---|
| all | 30-58 | 0-1 | 0-8 |
| 5,000 | 59-92 | 0-0 | 0-5 |
| 2,000 | 32-68 | 0-4 | 1-11 |
| 1,000 | 19-39 | 0-3 | 3-9 |

The rest is "undecided" or "inconsistent with all". So the price of few false names is that the method is often silent, above all under 5,000 words. The limits were added after the first version had failed on these same texts, so they were tried again on 28 works that took no part: see [scientific-validation.md](scientific-validation.md). They held.

If the method names strangers or wrong authors in more than 10 percent of the trials, or finds fewer than half of the known authors, `authorship` does not use that feature set for the corpus at hand. The default is the 200 and the 500 most frequent words, because character triples were often too weak here.

A small corpus makes the answer fragile. In a trial with three invented authors and four texts each, one random word was added to every 1,500-word text, 90 times over. The true author was named in 73 runs; in 17 one of the two feature sets rejected everybody, which the program reports as undecided. No run named a wrong author. The same texts always gave the same answer. With a corpus of this size, repeat the comparison after leaving out single texts before relying on it.

## What this does not show

- The pages name no edition. Editors and typists may have helped to separate the authors.
- One genre, one half-century, eleven authors, unequal numbers of texts. Among the most frequent 500 and 1,000 words there are words of topic and names.
- These tables say nothing on Old or Middle Georgian, on verse, or on translations. First figures for verse and old prose, and they are weak ones, are in [scientific-validation.md](scientific-validation.md).
- `rolling` was tested on invented texts only. It prints its error rate on the known texts of your corpus.

## Left out

- Classifiers such as support vector machines: with a few texts per author they would be tuned on noise.
- Distances over parts of speech and syntax: there are no reliable analyses to count.
