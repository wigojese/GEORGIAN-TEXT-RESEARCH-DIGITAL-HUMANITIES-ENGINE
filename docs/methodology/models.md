# Models

The program trains nothing at your computer that you do not start, ships no neural model and calls no language model. What it has:

| Model | Kind | Learned from | Measured | Use |
|---|---|---|---|---|
| Attested forms (`gtrdh annotate --forms`) | table of word forms with their readings; unknown words by ending | the treebank files you name; its fingerprint, size and names are stored with each run | lemma: Old 79-83%, Middle 71%, Modern 83-93%; attested words 95%, guessed 62% (Old GLC) | drafts; a person corrects them |
| UDPipe 2 (`gtrdh annotate --udpipe`) | neural tagger of LINDAT, Prague | modern Georgian treebanks | lemma: Old 64-68%, Middle 70%, Modern GLC 95% | only if the rights record allows sending the text away |
| Proposed borders (`divisions`) | logistic regression with six visible weights | chapter headings of 47 works, 14 authors, almost all new prose | 31-38% of chapters found, 31% of proposals right, author left out | a list to choose from |
| Candidates for names (`names`) | fixed rules and rarity | nothing | 23 of 40 names at best, 6 of 25 at worst | a list to choose from |
| Authorship (`authorship`) | distances and the impostors method; two limits | each time the known texts of your corpus | see [scientific-validation.md](scientific-validation.md) | three answers, one of them "undecided" |
| Topics (`topics`) | NMF or LDA | each time your corpus | coherence, stability, share of one author, printed with each topic | exploration |

## Tested and left out

| Model | Result | What would change our mind |
|---|---|---|
| paraphrase-multilingual-MiniLM-L12-v2, search by meaning | right passage first in 6 of 36, shared words 35 of 36 | a model shown to work on Georgian of the period |
| Stanza for Georgian | needs a large old library; trained on modern texts, which UDPipe covers | figures for Old Georgian |

Never tried, because no computer with a graphics card or no data was there: training on Old and Middle Georgian, recognition of handwriting, coreference.

## Language models

The program can be used from Claude with the skill in `.claude/skills/`. What a language model proposes is stored as kind E with model, provider and prompt, needs a passage that the database compares with the text, and stays "proposed" until a person decides. Several checks in the validation were made by the language model that wrote the program. They are named as such and are not independent.
