# GTR-DH: scientific and technical architecture

Designed 24 December 2026, approved 25 December 2026, revised the same day after reading nine texts on Georgian verse theory and after building the import. Updated the same day after Phase 7. Code exists for import, metadata, provenance and storage (Phase 5), normalization, words, sentences and readings (Phase 6), and counting and comparison (Phase 7).
The schema is in `migrations/`. Reasons are in `docs/decisions/decision-records.md`. "Checked" below names what was run.

## 1. What the system must guarantee

1. A measurement can always be told apart from an interpretation. Six result kinds (A source, B measurement, C inference, D machine-learning prediction, E language-model interpretation, F human annotation) are stored as a mandatory column, never inferred later.
2. Every result leads back to a passage, a run or a publication that was actually read.
3. The original text is never changed. Every later form of the text points back to it by character position.
4. "Cannot be established" is a normal, stored outcome.

Non-goals for the first version: many simultaneous users, a public website, automatic authorship verdicts, handwriting recognition, a graph database.

Assumption to correct if wrong: the first version runs on one computer or one server for one researcher or a small team.

## 2. System shape

```mermaid
flowchart TB
  subgraph IN[Sources]
    F[Files: TXT, DOCX, PDF, TEI, HTML, CSV]
    U[UD treebanks]
    X[GNC concordance export, TSV]
  end
  subgraph CORE[Python package gtrdh]
    ING[ingestion]
    PRE[preprocessing]
    LIN[linguistic]
    ANA[analysis modules]
    EVI[evidence]
    REP[reporting]
    RUN[run recorder: logs every step]
  end
  subgraph STORE[Storage]
    PG[(PostgreSQL 16)]
    FS[(Write-once file store, by SHA-256)]
  end
  subgraph OUT[Ways in]
    CLI[Command line]
    API[HTTP API, FastAPI]
    SK[Claude skill]
    UI[Web interface, Phase 12]
  end
  EXT[Model adapters: UDPipe, Stanza, LLM providers]
  IN --> ING --> PRE --> LIN --> ANA --> EVI --> REP
  CORE <--> PG
  CORE <--> FS
  LIN <--> EXT
  ANA <--> EXT
  CLI --> CORE
  API --> CORE
  SK --> CLI
  UI --> API
```

One Python package holds all scientific logic. The command line, the API, the Claude skill and the web interface are thin and call the same functions, so a number cannot differ between them. Long tasks run in a worker process that takes jobs from a table in PostgreSQL. No message broker is needed at this size.

R is optional. Delta and Zeta are implemented in Python and checked against `stylo` output on a machine that has R. `stylo` is never fed raw Georgian without a custom tokenizer, because its default one drops Nuskhuri and Mtavruli (Phase 1 finding).

## 3. Module interfaces

Every analysis module is a function with the same contract:

```python
class Method(Protocol):
    card: MethodCard                 # question, variables, assumptions, confounders, limits, maturity
    Params: type[BaseModel]          # validated parameters, no hidden defaults
    def check(self, corpus: CorpusView, params) -> list[Problem]: ...   # too short, mixed genre, no licence ...
    def run(self, corpus: CorpusView, params, seed: int) -> RunOutput: ...
```

`CorpusView` gives read-only access to a frozen corpus version and to one chosen layer. A module never opens files or the database by itself. `RunOutput` carries results with their kind (B, C, D or E), uncertainty where it applies, passages, warnings and artefacts. The run recorder writes everything, including failures.

| Module | Reads | Produces | State of feasibility |
|---|---|---|---|
| A Ingestion | files | source file, document version, diplomatic layer | feasible now; scanned PDF needs OCR, deferred |
| B Preprocessing | diplomatic layer | corrected, normalized, analytical layers with alignment | feasible now |
| C Lexical | tokens, lemmas | frequency with dispersion, concordance, collocation, keyness | feasible now on word forms; lemma counts only where lemmas were checked |
| D Morphology, syntax | tokens | annotation sets with alternatives | modern Georgian usable; Old and Middle Georgian draft only |
| E Stylometry | feature tables | distances, clusters, validation, stability | methods feasible; Georgian reference corpora missing |
| F Narratology | segments, tokens | proposed segments, speech passages | human annotation first; no Georgian training data found |
| G Characters | tokens, mentions | registry, mentions, typed relations | half-manual at first |
| H, I Themes, motifs | lemmas, segments | word-list themes, motif occurrences | word lists feasible; topic models experimental |
| J Intertextuality | tokens, n-grams | passage pairs with class | exact and near reuse feasible; semantic search experimental |
| K Historical semantics | lemmas by period | attestations, collocates by period | concordance-based only; embeddings deferred, too little text |
| L Poetry | verse segments | syllables, constant word breaks, rhyme candidates; parses per school | counting feasible on modern spelling; a parser for the two-part school looks feasible, untested; stress and enjambment are human annotation |
| M History, geography | mentions | places with stated uncertainty | manual registry first |

Rules fixed by the literature read so far (sources and how much of each was read: `docs/bibliography/`):

- Frequency is never shown without dispersion and the definition of the parts.
- Keyness uses Zeta or Eta with a text-level test. Log-likelihood may be shown but not used as the test.
- Attribution runs several feature sets side by side, needs known texts and a control corpus, and can answer "none of these" or "undecided". Texts under 1,000 words are refused; the working minimum is set for Georgian by experiment.
- A network is built from typed, passage-bearing relations. Co-occurrence is its own type and never becomes friendship. Results are shown for at least two unit definitions, with stability under resampling.
- Community detection reports modularity next to a random baseline.
- Topic models and embeddings carry an "experimental" label.
- Narrative markup: scenes, narrative levels, speech and events are separate schemes over the same text. The first pilot is manual, by at least two people on the same passages, with agreement computed before any automation. Published annotators reached 0.73 (Krippendorff's alpha) on four event types in German prose. Automatic event detection needs a dependency parser, so it is ruled out for Old Georgian at the accuracy in section 5.
- A plot curve built from events is an exploratory view. Its weights and smoothing window are visible parameters. In the study that proposed it, mean correlation with readers' summaries was at most 0.16.
- Verse: syllables, lines, stanzas and word breaks that recur at the same place are measurements (kind B). Rhyme candidates are B by a stated rule. Stress, feet and metre are interpretations (kind C or F), stored per school, because Georgian verse is described as syllabo-tonic (Gatserelia), syllabic (Tsereteli, Khintibidze) and two-part (Silagadze). Several parses of one line may stand side by side, and "does not fit" is stored too: the two-part rules do not cover iambico (5+7).
- Line length alone does not name a metre. The position of the constant word break through the poem is stored with it.
- Verse parts are addressed by character, not by token. In a stress metre a foot can end inside a word, and a rhyme can cover parts of two words. Whole-word segments are a stricter rule of the syllabic and two-part schools and are checked when such a parse is saved.
- Rhyme has four separate properties: place, length in syllables, exactness, and whether it crosses a word border. Fixed forms are a vocabulary with a rhyme scheme.
- Enjambment is annotated by a person. Software may only list places where a sentence runs over a line end.

## 4. Data model

The migrations create 55 tables. The backbone:

```mermaid
erDiagram
  WORK ||--o{ EXPRESSION : "original, translation, redaction"
  EXPRESSION ||--o{ WITNESS : "manuscript, inscription, edition"
  WITNESS ||--o{ DOCUMENT : "digital text"
  RIGHTS_RECORD ||--o{ DOCUMENT : governs
  DOCUMENT ||--o{ DOCUMENT_VERSION : has
  SOURCE_FILE ||--o{ DOCUMENT_VERSION : "comes from"
  DOCUMENT_VERSION ||--o{ REPRESENTATION : "4 layers"
  WITNESS ||--o{ WITNESS_PART : "undertext, colophon, later leaves"
  REPRESENTATION ||--o{ SEGMENT_SET : "divided by"
  SEGMENT_SET ||--o{ SEGMENT : holds
  REPRESENTATION ||--o{ TOKEN : contains
  REPRESENTATION ||--o{ ANNOTATION_SET : "annotated by"
  TOKEN ||--o{ TOKEN_ANALYSIS : "alternatives"
  ANNOTATION_SET ||--o{ TOKEN_ANALYSIS : holds
  LEMMA ||--o{ TOKEN_ANALYSIS : names
  CORPUS_VERSION ||--o{ CORPUS_MEMBER : freezes
  REPRESENTATION ||--o{ CORPUS_MEMBER : "is in"
  CORPUS_VERSION ||--o{ ANALYSIS_RUN : "input of"
  METHOD ||--o{ ANALYSIS_RUN : uses
  ANALYSIS_RUN ||--o{ RUN_RESULT : gives
  CLAIM ||--o{ CLAIM_EVIDENCE : "rests on"
  EVIDENCE ||--o{ CLAIM_EVIDENCE : "supports or contradicts"
  REPRESENTATION ||--o{ EVIDENCE : quoted
  RUN_RESULT ||--o{ EVIDENCE : cited
```

Points that differ from an ordinary text database:

- Work, expression, witness and document are separate, so a translation, a redaction and a copy cannot be confused in authorship work. The idea follows FRBR/LRM; full CIDOC CRM is an export question.
- Author, date and place are `assertion` rows with a source and a certainty. Two scholars may disagree and both stay visible.
- `tokenization` is one division of one layer into words, with rules, version and period. A layer may have several; sentences, readings and frozen corpora point to one of them.
- `token` is what stands in the text. `token_analysis` addresses (token, part), because one written word may hold two syntactic words: ამისთჳსცა is ამის + თჳსცა. The test texts contain 2,239 such words.
- A lemma stores its convention. The two modern Georgian treebanks disagree (third person form against masdar), so lemmas are linked, never merged.
- A segment belongs to a `segment_set`: one scheme, one guideline version, one annotator or run. Two annotators or two schools of metrics can mark the same text without overwriting each other.
- A manuscript may have parts (`witness_part`): undertext, overtext, replaced leaves, colophon, later notes. Each has its own script, hand and date.
- A date is stored as written and as a range of years. The Georgian era gives year N as (N-5605)/(N-5604) CE, with the year starting on 1 September; both examples in the COMSt handbook fit (6468 is 863/864, 6585 is 980/981). The koronikon repeats every 532 years, so alone it gives several candidates and the system lists them all.
- Script type gives only wide limits (for example, no mkhedruli manuscript is expected before the tenth century). The system never dates a manuscript from its script by itself; a palaeographic date is somebody's statement.
- `reading.variation` says what is seen (for example "absent here"). Whether it is an omission, an addition or an error is a `variant_judgement` with a person, a direction and a reason.
- Places carry geometry only together with a statement of uncertainty.

## 5. Text layers and Georgian processing

```mermaid
flowchart LR
  R[Raw file, SHA-256] --> D[Diplomatic text]
  D --> C[Corrected text]
  C --> N[Normalized text, named profile]
  N --> A[Analytical text]
  A --> T[Tokens and sentences]
  T --> L[Lemma, morphology, syntax: draft]
  L --> H[Human check]
  H --> V[Checked annotation]
  D -. alignment by character position .- N
```

- All positions are Unicode code points, from zero, end excluded, as in the W3C Web Annotation model.
- NFC is checked, not silently applied. Case functions are never applied: Python `lower()` turns Asomtavruli into Nuskhuri and `upper()` turns Mkhedruli into Mtavruli.
- A profile is a versioned list of rules for one period and one purpose, for example "Old Georgian, spelling variants of ჳ and ჲ kept, Mkhedruli transliteration added". Each change keeps its rule name in the alignment table. There is no universal profile.
- Models that do not know Asomtavruli, Nuskhuri or Mtavruli receive the Mkhedruli layer; the original stays.

Annotation by period, with accuracy measured in Phase 2 on gold tokens (lemma / part of speech / labelled dependency, percent):

| Text | Best tested | Score | Policy |
|---|---|---|---|
| Modern, GLC test | UDPipe, GLC model | 94.9 / 97.2 / 80.4 | automatic, model named |
| Modern, GNC test | Stanza GNC for lemma, UDPipe GNC for the rest | 88.3 / 92.2 / 78.3 | automatic, model named |
| Old, GLC treebank | UDPipe, GLC model | 67.6 / 72.4 / 27.9 | draft, human check |
| Old, OGLauRo | UDPipe, GLC model | 64.2 / 74.8 / 37.3 | draft, human check |
| Middle, MidGLauRo | UDPipe, GLC for lemma, GNC for the rest | 69.8 / 79.7 / 48.4 | draft, human check |

Measured in Phase 6 with our own look-up of attested forms (lemma / part of speech): Old GLC 82.7 / 79.9, Old OGLauRo 79.3 / 78.3, Middle 71.3 / 73.2. For Old Georgian it replaces UDPipe as the first draft. Still a draft with human check. Conditions: `docs/methodology/preprocessing.md`.

New finding for training: in the Old Georgian-GLC treebank 365 of 734 training sentences and 11 of 122 development sentences are marked `automatic-draft` by its authors. The 376 test sentences carry no such mark. Training must weigh or exclude the drafts, and the test set stays closed.

## 6. Model architecture

Every model sits behind an adapter with a name, version, licence, provider and the periods it was tested on. `model_evaluation` holds scores with the data set, its version and the number of cases. A method moves from experimental to tested to validated only with stored evaluations for that language period, and the interface shows the label.

Language models:

- They receive numbers from finished runs and passages, and return schema-checked JSON.
- They propose: characters, relations, themes, segment borders. Proposals enter as kind E with status "proposed".
- They cannot write into measurement tables. Quotations they return are compared with the source text by the database; a mismatch is rejected.
- A text goes to an external provider only if its rights record allows it. This is refused in the database too, not only in the interface.
- Provider, model version, prompt version and parameters are stored. Keys come from the environment.

Later experiment, needs a GPU: joint training of a parser on Old, Middle and modern Georgian treebanks.

## 7. Provenance

`analysis_run` stores the question, frozen corpus version, preprocessing, parameters, seed, model and library versions, duration, errors, and which earlier run it repeats and what was changed. Finished runs are final. Export maps to W3C PROV: run is an activity; file, layer and result are entities; person and software are agents.

A corpus version is frozen before a publishable run and needs a datasheet, a sampling frame and a role for each text: development, reference, application or control.

## 8. Evidence and claims

```mermaid
flowchart LR
  P[Passage] --> E[Evidence]
  M[Run result] --> E
  B[Publication that was read] --> E
  E --> C[Claim: kind A to F, support category 1 to 7]
  C --> S{Evidence fits the category?}
  S -- no --> X[Stays proposed]
  S -- yes --> H{Recorded human review}
  H -- confirmed --> OK[Confirmed]
  H -- rejected --> NO[Rejected, kept]
  H -- revised --> C2[New claim, linked to the old one]
```

The database refuses: a quotation that differs from the text, evidence from a publication that was not consulted, a confirmed claim without fitting evidence and a human review, a confirmed character relation without a passage. Whether two publications are really independent is a human judgement; the database only counts them.

## 9. TEI

- Import exists: divisions, paragraphs, verse, lines, supplied, deleted and unclear text, notes. It was run on 501 inscriptions of the Epigraphic Corpus of Georgia (EpiDoc).
- The TEI file is kept as the source. Two layers are derived from it in one pass by the rules in `docs/methodology/tei-import.md`: what stands in the witness, and the editor's reading. Editorial marks become segments. The header gives hints, not metadata.
- Export in Phase 11: text with stand-off annotation, apparatus (`app`, `rdg`, `wit`), witness readings kept apart from conjectures.
- Collation follows the five steps of the Gothenburg model: tokenization, normalization, alignment, analysis with correction by hand, visualisation. Every witness is transcribed in full; a base text is optional. CollateX is the candidate tool and has not been run yet.
- A stemma is a hypothesis that can be refuted, and mixed copying can make a tree impossible. It gets its own design in Phase 11 and is not in the schema.
- A round-trip test on real files is the acceptance criterion. Loss is listed, not hidden.
- Distributed Text Services 1.0 is a candidate for a public text API later.

## 10. Rights

Each text has a rights record that says what may be stored, shown in full, shown as a snippet and how long, exported, sent to an external model or used for training. Default is no. Corpora, uploads and database dumps stay outside the public repository; `gtrdh guard`, also used as a commit hook and in the automatic tests, blocks data folders, keys and large files. For restricted texts the export contains counts and positions, not quotations. The legal sources read cover German and EU law; Georgian law needs a lawyer.

A text layer typed in an old font keeps its codes as a separate layer; only verified font tables are used (`docs/methodology/legacy-encoding.md`).

Input safety: no external entities in XML, size limits, generated file names, no execution of document content.

## 11. Validation

| Level | What | When |
|---|---|---|
| Unit | Unicode, offsets, tokenization, statistics against hand-computed values | every change |
| Database | `tests/integration/test_database_rules.py` | every change |
| Integration | import to report on a small open text | every change |
| Scientific | known-answer problems: texts of known authorship, planted quotations, random networks | each method, before the label "tested" |
| Linguistic | separate gold sets for Old, Middle, New and Modern Georgian | each model |
| Reproduction | the same run twice gives the same numbers | each release |

Splits are by whole text, never by random chunk, to avoid leakage. Development and test sets are separated before the first experiment. Intervals come from bootstrap over texts, multiple tests are corrected, null results stay in the record.

## 12. User interface (Phase 12)

Georgian first, English prepared. Reader in the centre: selecting a word opens lemma, analyses, frequency with dispersion, concordance and links. The 26 sections in the specification and three new ones (views, stories, saved) are grouped into nine spaces: Library, Reader, Analysis, Compare, Views, Stories, Saved, Research, Reference.

Every number shows its kind, method, corpus version and run. Every chart has a "how this was computed" panel and a table view. Colour is never the only signal. 

Built: one page in plain JavaScript over a local HTTP API; pictures are drawn by the program as SVG and are the same in the interface and in reports (decisions 52 to 58). What was selected in the text is answered by `app/reader.py` from stored runs only. The page speaks Georgian; an English version would need the labels in `labels.py` and the sentences in `app.js` translated.

Security: bound to 127.0.0.1, key per start, checks of host and origin, content policy without foreign sources, size limit for uploads, generated names for stored files, no access rights for several users.

### Views and stories (`src/gtrdh/visual/`)

```
stored runs -> adapters.py -> data of a family -> form-*.js (setup, draw, progress)
                                ^                     |
registry.py: forms, controls ---+---- spec.py: View, Story, checked against the runs
                                      saved.py: versions   publish.py: folder that works alone
```

A family is a kind of question (characters, style, words, echoes) and its forms read the same data. A form is described in `registry.py`: what it shows and hides, its encodings, the tables it needs, its controls, what a phone shows. `spec.check` refuses a view whose run, state or groups do not fit. The server sends places in the text, never quotations, with the data; passages are fetched by place and cut by the rights record. The page consists of plain ES modules and d3 7.9, served by the program itself. `scroll.js` turns the position of a section into a state (`steps`) or a number from 0 to 1 (`travel`); a form does not know that it is being scrolled.

`compose.py` reads the stored results as facts with numbers, recommends a direction, drafts a story or writes a brief, checks a proposal against the facts and turns decisions into a story (`visual_proposal`, `visual_decision`). In the browser `editor.js` is both the desk for stories and the review of a proposal; `export.js` writes SVG, PNG and CSV. They and `studio.js` belong to the interface and are not copied into an exported story.

Look and research are kept apart: controls of role `look` change the drawing, `filter` leaves something out and says so, parameters of an analysis can only be changed by a new run.

## 13. Repository

The structure in the specification is kept with two changes: Python code lives in `src/gtrdh/` as one installable package instead of `backend/`, and `data/` in the public repository contains only small open samples and manifests. Empty folders are not created.

## 14. What was checked

Phase 12: all 26 sections and a run through reading, import, corpus, analysis, link review and report in Chromium at 1440 and 390 pixels, light and dark, without script errors. Reports in all formats; the TEI file is valid against `tei_all`. Backup, restore and deletion on a copy of the database with 178 texts. Not checked: other browsers, screen readers, and whether people find their way.

Phases 8 and 9: speech, borders, names and speakers on uploaded Georgian literature and treebanks. Numbers, limits and the list of features that were left out are in `docs/methodology/narrative-and-characters.md`. The program notes in every run which marks, register and readings it used.

Phases 6 and 7: borders of words and sentences and readings against five treebanks, distances against stylo, attribution on 108 stories of 11 known authors. The first run on novels showed that the database read the whole text again for each word; the checks were rewritten. The first attribution rule failed when the true author was missing and was replaced. Numbers are in `docs/methodology/`, scripts and all results in `validation/`.

Phase 5, on real files: 501 inscriptions and nine Word files in an old font were imported; the integrity check found no difference afterwards. The first run exposed a wrong alignment between the two TEI layers, refused by the database and then corrected. Details are in the two methodology files. The automatic tests are in `tests/`.

Phase 3, on the schema:

- 39,189 written words (41,459 syntactic words) of Old, Middle and Modern Georgian were loaded from four treebank test files; every word matched its position in the text.
- 23 of 23 checks passed. Five are new after the second reading round: two metrical analyses of one line side by side (5+3+5+3 and 8+8 syllables), a segment that cannot join another text's set, separate dates for the layers of a palimpsest, a layer that cannot be filed under another manuscript, and a collation that cannot call a reading an omission.
- Volume test, run on the first version of the schema, with 5,016,192 words, made by repeating the same texts 127 times. A 100-line concordance took 2.7 ms when context came from neighbouring words and 1,172 ms when it was cut from the stored text, so the first design was chosen. A frequency list of all words took 246 ms. The table with indexes takes 768 MB. Repeated texts have few different words, so a real corpus of this size will be slower. The word table did not change in the revision; a shorter run on the revised schema with 1,018,914 words gave 2.5 ms for the concordance.
- The reading showed that the earlier segment table could not hold two analyses of one text by the same scheme; this is corrected.
- Two mistakes in the first draft were found by running it: a hash column PostgreSQL does not allow, and no place for two syntactic words inside one written word. Both are corrected.

Not checked: many users at once, stylometry on Old and Middle Georgian or verse, the two TEI layers against the judgement of an epigraphist.

## 15. Risks and open problems

1. Full texts of the large corpora (Ilia State University and GNC) are not available without agreements. The open pilot is small.
2. Old Georgian annotation needs human hours. Without them modules C, D and K stay at word-form level for old texts.
3. No Georgian reference corpus for authorship was found. Module E was tested on Wikisource stories whose edition is unknown; conclusions need texts from known editions.
4. The OGLauRo licence is stated differently in two places; the stricter one is followed.
5. Reading is still partial. On Georgian verse one article, one encyclopedia entry and nine unpublished teaching texts were read; the books of Gatserelia, Tsereteli, Silagadze and Khintibidze were not, so their views are known second-hand. No published Georgian scheme for narrative annotation was found. The COMSt handbook calls its Georgian sections preliminary, and it describes the state of 2015.
6. `hfst` is GPL-3.0. If used, it is an optional separate tool, so that it does not decide the licence of the whole project.

## 16. Changes to the phase plan

- The Claude skill names only commands that exist. Workflows for later modules describe the method and say that the module is missing. For this reason Phase 5 was built before the skill of Phase 4; both were approved together.
- Basic TEI import moved from Phase 11 to Phase 5, because the best open Old Georgian source is TEI. TEI export stays in Phase 11.
- The pilot text selection (specification section 16) is `docs/research/pilot-selection.md`.
