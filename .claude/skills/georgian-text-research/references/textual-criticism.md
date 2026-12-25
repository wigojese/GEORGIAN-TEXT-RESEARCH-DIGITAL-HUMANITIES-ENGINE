# Textual criticism and manuscripts

## What is being compared

Work, version (original, translation, redaction), witness (manuscript, inscription, edition) and digital text are four different things. Say which one a statement is about.

## Collation

The steps are tokenization, normalization, alignment, analysis with correction by hand, and display [@txt-collatex]. Transcribe each witness in full before choosing a base text, and keep what you see apart from what you think happened [@txt-bausi-2015].

| Seen | Judged by a person |
|---|---|
| the word is absent here | omission here, or addition elsewhere |
| two letters differ | error, dialect, sound change, spelling habit |
| the order differs | scribe's change or different model |

Software finds differences; it does not know their direction. A family tree of manuscripts is a hypothesis, and mixed copying can make a tree impossible [@txt-bausi-2015].

## Layers of a transcription

- diplomatic: what stands there, with abbreviations marked
- corrected: the editor's reading
- normalized: for searching

Every addition by an editor must stay visible. TEI has elements for this [@txt-tei-p5]; our import rules are in `docs/methodology/tei-import.md`.

## Dating

- Script gives only wide limits: Mkhedruli manuscripts are not expected before the tenth century [@txt-bausi-2015]. Never date a manuscript from its script yourself; report who dated it and why.
- Year N of the Georgian era from Creation is (N - 5605)/(N - 5604) CE, and the year begins on 1 September. The koronikon repeats every 532 years, so alone it gives several candidates; list them all [@txt-bausi-2015].
- Undertext, replaced leaves, colophon and later notes each have their own date.

## Georgian material

Mravaltavi are collections with a history of their own; the position of a text in the collection is evidence [@geo-gippert-mravaltavi-2016]. For automatic reading of Georgian manuscripts there is a published model and report [@geo-gippert-htr-2024]; its output is a draft.

## Images

Do not copy manuscript images into the project without permission of the holder. Link to them and give the shelfmark and folio.
