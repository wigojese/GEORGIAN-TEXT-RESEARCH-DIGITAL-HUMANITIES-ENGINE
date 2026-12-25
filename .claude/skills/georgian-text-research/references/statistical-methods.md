# Statistical methods

## Choose by question

| Question | Use | Do not use alone |
|---|---|---|
| how common is a word | frequency per 10,000 words with dispersion | raw count |
| is it spread or clustered | DP or DPnorm, and the number of texts with it | Juilland's D with many parts: it runs too high [@cor-gries-2020] |
| which words mark one group | Zeta or Eta, with a test on texts | log-likelihood on pooled words |
| do two groups differ | Wilcoxon or bootstrap over texts | chi-square over words |
| which words go together | two measures and the raw counts, with a lower limit | mutual information: it overrates rare pairs [@cor-oakes-1998] |
| what is central in a network | the measure that fits the question, with its definition | one "importance" score [@net-freeman-1978] |

Reasons:

- Two words with the same frequency can be spread over all parts of a corpus or stand in one part. Do not fold frequency and dispersion into one number [@cor-gries-2020].
- When random halves of the same corpus were compared, chi-square and log-likelihood gave p-values that were not evenly spread for 58 and 65 percent of the words, so they cannot be trusted. Tests on texts did far better [@cor-lijffijt-2016].
- In a comparison of nine measures, Zeta and Eta found the best words for telling groups apart; the lead vanished with very long word lists [@cor-du-2022].

## Rules

1. The independent unit is the text, or the author if several texts share one. Pieces of one text are not independent.
2. With fewer than about ten texts in a group, describe and do not test. Ten is our rule of thumb, not a published limit.
3. Give the size of the difference and an interval, then the p-value if any.
4. Correct for the number of words tested, and say how many were tested.
5. Compare samples of equal size if the measure depends on length. The share of different words always falls as a text grows.
6. Say what the parts of the corpus are; dispersion depends on it.
7. A finding of nothing is reported as that.

## Topics and vectors

Topic models are exploratory. In one comparison on short English posts newer methods read better, yet results varied between runs [@top-egger-2022]. People may find a statistically better model less meaningful [@top-chang-2009, abstract]. Word vectors from small corpora are unstable [@top-antoniak-2018, abstract]; the open Old Georgian material is far too small. Work with dated examples instead.

## Networks

A method for finding groups returns groups even in a random network. Compare modularity with a random baseline [@net-newman-2004]. Rankings by centrality can change with small changes in the data, so resample the scenes and show how stable the order is; the published procedure is for statistically estimated networks [@net-epskamp-2018], and applying it to characters is our own step.
