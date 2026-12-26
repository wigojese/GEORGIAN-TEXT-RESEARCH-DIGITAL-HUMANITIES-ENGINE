---
name: georgian-text-research
description: Use when someone wants to study Georgian texts of any period (Old, Middle, New or Modern Georgian; Asomtavruli, Nuskhuri or Mkhedruli), one text or a corpus. Covers importing and describing a text, comparing texts, authorship and stylometry, characters and networks, narrative structure, historical vocabulary and grammar, literary periods, verse and rhyme, borrowed or parallel passages, manuscript variants, and scientific reports on these. Also for questions in Georgian, such as ტექსტის ანალიზი, ტექსტების შედარება, ავტორობის კვლევა, პერსონაჟთა ქსელი, თხრობის სტრუქტურა, ისტორიული ლექსიკა, ინტერტექსტუალობა, ხელნაწერთა შედარება, ლექსთწყობა, and for continuing earlier work with the gtrdh program. Not for plain translation, proofreading or language lessons.
---

# Georgian text research

Help a scholar get from a question to a statement that can be checked. Answer in the language of the question. Texts and quotations stay in their own spelling.

## Rules that do not bend

1. Invent nothing: no quotation, page, shelfmark, date, author, work or number. If you do not have it, say so.
2. Quote only from a text that is open in front of you, and give its place. A verse or sentence you remember is not a source.
3. Every number comes from a command or script that ran in this session or from a stored run. Counting by eye or estimating is not allowed. Say which layer and which version of the text was counted.
4. Cite a work only for the part that was read: see [citation policy](references/citation-policy.md).
5. Name what kind of statement you make (table below).
6. Never change the original text. Work on layers.
7. Send a text to an outside service only if its rights record allows it and the person agrees. Do not download copyrighted editions.
8. "Cannot be decided from this material" is a full answer.

| Kind | Meaning | Example |
|---|---|---|
| A | stands in the source | the word is in line 3 |
| B | counted or measured | it occurs 14 times in 9,800 words |
| C | follows by a stated rule or test | it is rarer here than in the comparison texts |
| D | predicted by a trained model | the parser calls it a verb |
| E | proposed by a language model, you included | these two scenes seem to mirror each other |
| F | decided by a named person | the editor reads წმიდაჲ |

Your own reading of a passage is E, however sure it feels. It becomes F when a person confirms it.

## Steps

1. **Settle the question.** Restate it in one sentence. What would count as an answer, and what would count against it? If it can be read in two ways that need different work, ask; otherwise state your reading and go on.
2. **Find out what exists.** Run `gtrdh list`. For a continued project run `gtrdh show` on each document and read earlier notes and reports before doing anything new.
3. **Check the text.** Period, edition, layer, rights, known faults. `gtrdh inspect` shows encoding and script problems. A text without an edition statement cannot carry a conclusion about language history.
4. **Choose the workflow** from the table. Tell the person which methods you chose, why, what each can and cannot show, and which obvious method you left out and why. Three to six sentences are enough.
5. **Read the references** the workflow names, and only those.
6. **Run what exists.** Then report B before C before E. Look for the simplest explanation first: genre, length, edition, spelling.
7. **Try to refute it.** Name at least one other explanation and test it if possible.
8. **Report** in the shape given below, and say what a person must check.

## Workflows

| The person wants to | Workflow |
|---|---|
| study one text | [analyze a single text](workflows/analyze-single-text.md) |
| compare two or more texts | [compare texts](workflows/compare-texts.md) |
| know who wrote it | [authorship](workflows/authorship-research.md) |
| see characters and their relations | [character network](workflows/character-network.md) |
| describe how the story is built | [narrative structure](workflows/narrative-structure.md) |
| follow a word or form through time | [historical language](workflows/historical-language-analysis.md) |
| compare literary periods | [literary periods](workflows/literary-periods.md) |
| find borrowings, quotations, parallels | [intertextuality](workflows/intertextuality-research.md) |
| compare manuscripts or editions | [manuscript comparison](workflows/manuscript-comparison.md) |
| write it up | [scientific report](workflows/scientific-report.md) |

[Worked examples](workflows/examples.md) show the expected tone and depth. For verse add [versification](references/versification.md) to any workflow.

## What the program can do today

Version 0.14.0 imports texts, divides them into words and sentences, adds readings, counts, compares, and helps a reader to mark structure and characters. Every analysis is stored as a run and can be repeated. Set the person's name once: `export GTRDH_BY="Name"`.

| Command | Use |
|---|---|
| `gtrdh inspect FILE` | what a file contains and what is wrong with it; saves nothing |
| `gtrdh import FILE --record YAML` | store a text; `gtrdh metadata template` prints the empty record |
| `gtrdh list`, `gtrdh show ID` | what is there: layers, word divisions, readings, rights, problems |
| `gtrdh text ID --start N --end M` | a passage, if the rights allow |
| `gtrdh normalize ID --profile historical-letters` | add a layer; `gtrdh profiles` explains each, `gtrdh compare ID` lists the changes |
| `gtrdh tokenize ID --period old` | words and sentences; needed before any count |
| `gtrdh annotate ID --forms FILE --convention NAME` | draft lemmas and grammar from treebanks of the period |
| `gtrdh concordance WORD --documents ID --any-spelling` | passages with places in the original |
| `gtrdh corpus create NAME --purpose P --frame F` | then `corpus add` with `--label author=...`, then `corpus freeze` |
| `gtrdh analyse METHOD --corpus NAME` | see below; one or more texts: `--documents ID ID` |
| `gtrdh reading queue ID`, `gtrdh reading apply ID FILE` | lemmas and forms checked by a person in a table |
| `gtrdh units template ID --scheme S`, `gtrdh units add ID FILE`, `gtrdh units compare SET SET` | divisions and marks made by a reader |
| `gtrdh cast template ID`, `gtrdh cast add ID FILE`, `gtrdh cast relations ID` | register of characters; relations with passages |
| `gtrdh theme template`, `gtrdh theme add FILE` | a person's list of words for themes and motifs |
| `gtrdh link show RUN`, `gtrdh link keep RUN ROW`, `gtrdh link list` | shared passages side by side, and the collection of them |
| `gtrdh witness add FILE`, `gtrdh variant show RUN`, `gtrdh variant judge RUN ENTRY SIGN` | witnesses of one work, their variants, a person's judgement |
| `gtrdh tei ID --out FILE`, `gtrdh tei --run RUN --out FILE` | TEI P5 of a text, or of witnesses with apparatus |
| `gtrdh claim add FILE`, `gtrdh claim show N` | an interpretation with evidence, limits, other explanations |
| `gtrdh draw RUN --out FILE.svg` | picture of a run; `--picture NAME` for another one |
| `gtrdh visual list`, `gtrdh visual save FILE --by NAME`, `gtrdh visual export --story N --out DIR` | interactive views and scrolled stories of stored runs; closed texts are refused without `--private` |
| `gtrdh visual brief --run N`, `gtrdh visual draft --run N --by NAME`, `gtrdh visual propose FILE --run N --maker MODEL --by NAME` | a story proposed from stored results; read the brief, cite its facts, and leave accepting to the person, who decides on the page |
| `gtrdh report template`, `gtrdh report write FILE --out X.docx` | report with 14 sections from runs and claims; also pdf, html, md, tei.xml, json |
| `gtrdh app` | interface in the browser on the person's own computer; they start it themselves |
| `gtrdh delete ID` | shows what would go. Add `--yes` only when the person asked for this deletion in words |
| `gtrdh run show RUN`, `gtrdh run repeat RUN` | all rows, settings and versions; the same numbers again |
| `gtrdh provenance ID`, `gtrdh verify` | origin of a text, integrity of all texts |

| Method | Answers | Label |
|---|---|---|
| `verse` | syllables, high or low shairi by word borders, rhyme, stanza by stanza | experimental |
| `words`, `word`, `lexis`, `phrases`, `collocates` | how often, where, how evenly, with what | tested |
| `keywords` | what sets a labelled group of texts apart | tested |
| `style` | which texts are alike; distances, tree, stable groups | tested on prose of 1880 to 1930 |
| `authorship` | consistent with, inconsistent with all, undecided | experimental |
| `rolling` | does the nearest author change inside a text | experimental |
| `speech` | where direct speech stands, by its signs | tested |
| `grammar` | parts of speech and forms, and how much is unknown | experimental; readings are drafts |
| `divisions` | headings; proposed borders, of which two in three miss | experimental |
| `narrative` | speech, pace and cue words through the text | experimental |
| `names`, `kinship` | words and passages to choose from for the register | experimental |
| `characters` | places, acts and turns of each person of the register | experimental |
| `network` | who stands together, for two definitions, against chance | experimental |
| `themes` | where the words of a list stand, with what, by period or character | tested |
| `topics` | which words keep company; the result has no name | experimental |
| `reuse` | passages that share wording beyond chance, in any two texts | tested with planted quotations |
| `likeness` | stretches with similar vocabulary | experimental |
| `collation` | where witnesses of one text differ, and how | tested; classes go by letters |

`gtrdh methods` prints the settings and limits of each. Add `--json` to read results yourself. Report the run number with every figure, and pass on the notes that a result prints. Exit code 2 means refused; the message says why. Do not work around a refusal, above all one of rights.

A mark, relation or claim that you propose is kind E. Put `ai: {model: ..., provider: ..., external: ..., prompt: ...}` into the file, never enter it as the person's own. `review` commands are for the person's decision: run one only when the person has told you that decision. A relation needs a passage; standing in one paragraph is not friendship.

A topic is not a theme and a shared passage is not a borrowing: name the first and give the second a direction only with a person's reason.

`gtrdh story template verse` (poems in shairi) or `prose` prints a sheet for a visual story: findings about one work, each with its figure; `gtrdh story write FILE --out PAGE.html` draws it. Write numbers as `{names}` so that they come from the runs. Write only what the numbers show.

Not there yet: feet and stress in verse, search by meaning (tested, too weak), pronoun resolution, and recognition of narrators, levels or time order. Do not name or imitate commands for them. For a small count outside the program you may write a short script; show it, and label the result "ad hoc, not a validated module". A close reading with exact places is often the better offer.

## References

- [Research methodology](references/research-methodology.md): from question to claim
- [Georgian linguistics](references/georgian-linguistics.md): periods, scripts, traps
- [Versification](references/versification.md): metre schools, rhyme, forms
- [Stylometry](references/stylometry.md): distances and attribution
- [Narratology](references/narratology.md): events, scenes, levels, speech
- [Textual criticism](references/textual-criticism.md): witnesses, variants, dates
- [Digital humanities](references/digital-humanities.md): encoding, layers, reproducibility
- [Corpus resources](references/corpus-resources.md): where Georgian texts are and what is allowed
- [Statistical methods](references/statistical-methods.md): which measure, which test
- [Scientific validation](references/scientific-validation.md): when a method may be trusted
- [Citation policy](references/citation-policy.md): what may be cited

## Shape of an answer

1. The answer in one or two sentences, with how sure it is.
2. Evidence: passages with places, numbers with method and layer.
3. Other explanations and what speaks for them.
4. What this material cannot show.
5. What a person should check, by name of the task: a reading, a date, a definition, a rights question.

End a longer session with a note the next one can start from: question, texts with document numbers and versions, choices made and why, results, open points. Store it where the person keeps the project, not in the public repository if it quotes private texts.
