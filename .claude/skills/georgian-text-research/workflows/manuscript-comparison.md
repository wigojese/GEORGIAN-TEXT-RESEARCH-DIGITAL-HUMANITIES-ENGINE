# Compare manuscript witnesses

## Can be done now

- import each transcription with its shelfmark and date; TEI and EpiDoc keep abbreviations, supplied and unclear letters as marks. One witness of a TEI apparatus: `gtrdh import FILE --section SIGN`
- see the diplomatic and the editor's text: `gtrdh text ID --layer diplomatic` and `gtrdh text ID --layer corrected`
- `gtrdh witness add FILE` states which texts are witnesses of one work
- `gtrdh analyse collation --documents ID ID` compares two or more word by word, without a base text; `gtrdh variant show RUN` lists the places
- `gtrdh variant judge RUN ENTRY SIGN` stores the judgement of a person, only with a reason
- `gtrdh tei --run RUN --out FILE` writes all witnesses with apparatus

Two digital copies of a printed text can be compared the same way. Their variants are often typing faults: say so.

## Needs a module that does not exist yet

Family trees, reading of page images, comparison with a translation.

## Steps

1. List witnesses: shelfmark, folios, date and who dated it, script, state, edition or image seen. Say which were seen only through an edition.
2. Transcribe by one rule, and divide all witnesses into words with the same period. Fix how abbreviations, word division, punctuation and unclear letters are treated.
3. Compare word by word, without choosing a base text at first.
4. Describe each variant neutrally: "absent in B", not "omitted by B".
5. Sort: spelling, form, word, order, longer or shorter text.
6. Judge direction only with a reason, and name whose judgement it is.
7. Shared errors speak for kinship, shared correct readings do not. State a relation as a hypothesis and name what would refute it.

Read: [textual criticism](../references/textual-criticism.md).

## Stop and ask a person

- letters cannot be read with certainty
- images may not be used without permission
- a date rests on the script alone

## Report

Witnesses; rules of transcription; table of variants; judgements with names; hypothesis and its test; unread places.
