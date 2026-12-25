# Research methodology

How a question becomes a statement in this program. The longer version with sources, written for Claude but readable by anybody, is in the skill: [research methodology](../../.claude/skills/georgian-text-research/references/research-methodology.md), [statistics](../../.claude/skills/georgian-text-research/references/statistical-methods.md), [citations](../../.claude/skills/georgian-text-research/references/citation-policy.md).

## The path

1. **Question.** One sentence, with the texts it is about and the answer that would prove you wrong.
2. **Texts.** Import with origin and rights. State the edition. An unknown edition is written down as unknown.
3. **Corpus.** Choose by a stated frame, label everything in which the texts differ, freeze.
4. **Rule.** What counts as an instance of the concept? Write it with examples for and against before measuring.
5. **Run.** `gtrdh analyse`. Read the notes under the result before the numbers.
6. **Passages.** Open the places behind the number. A number whose passages you have not read is not yet a finding.
7. **Other explanations.** Genre, period, edition, length, one author, chance. The card of each method names the usual ones.
8. **Claim.** `gtrdh claim` or the interface: statement, evidence, limits, other explanations, confidence, reviewer.
9. **Report.** Joins runs and claims and adds no interpretation of its own.

## Six kinds of statements

| Kind | Meaning | Example |
|---|---|---|
| A | stands in the source | the title in the file |
| B | measured | 82 mentions of Vazhia |
| C | inferred by a method | consistent with the texts of author X |
| D | interpretation by a person | the mountain stands for freedom |
| E | proposed by a language model | |
| F | mark by a person after a scheme | this paragraph is a dialogue |

They are never mixed. D and E cannot become B by repetition.

## Words to use

- "earliest attested occurrence in the currently available corpus", not "first used"
- "consistent with the reference corpus associated with X under the selected model", not "written by X"
- "share this wording", not "borrowed", unless a person gives reasons for the direction
- "stand together more often than chance", not "are friends"
- "not significant" with few texts means "not known"

## Comparing

Compare within one genre and period, or say why not. Never compare raw counts of texts of different length. Use at least two settings and keep what survives. How often each test errs is in [scientific-validation.md](scientific-validation.md).
