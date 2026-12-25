# Visual stories

A visual story is one web page about one work. It says in plain words what the work is, lists what was found, and then shows the findings one after another. Each finding has a title that states it, a few sentences, a figure and a note on how far it can be trusted. The page scrolls like any other page. The program supplies the numbers and draws the figures. A person chooses the findings and writes the words.

## Two kinds

| Kind | For | Must have runs of | May have runs of |
|---|---|---|---|
| `verse` | poems in shairi with stanzas | `verse` | `characters`, `themes`, `style`, `reuse`, `authorship` |
| `prose` | prose | `speech`, `narrative` | the same |

`style`, `reuse` and `authorship` read a corpus that holds the work. The other runs read the work alone.

## Figures

| Figure | Shows | Kind | Run |
|---|---|---|---|
| `presence` | where a name or an entry of the word list stands along the text | both | `characters`, `themes` |
| `ties` | who is named in one paragraph or stanza, and how often | both | `characters`, `themes` |
| `nearest` | how near the other texts of the corpus stand in style, by author or by text | both | `style` |
| `shared` | passages in common with each text, in 10,000 of its words | both | `reuse` |
| `parallels` | pairs of such passages side by side | both | `reuse` |
| `habits` | words that spoke for the author, in 10,000 words | both | `authorship` |
| `quotes` | short places of the text and where they stand | both | none |
| `speech` | how much of each chapter is said aloud | prose | `speech`, `narrative` |
| `rhythm` | two lines divided into words and syllables | verse | `verse` |
| `kinds` | every stanza in order, high or low shairi | verse | `verse` |
| `borders` | after which syllable words end | verse | `verse` |
| `along` | how many stanzas hold an entry, in twenty equal parts | verse | `themes` |

A section without `figure` holds words only.

## Steps

```sh
gtrdh analyse verse --documents 1 --by "Your name"
gtrdh story template verse > story.yaml
gtrdh story write story.yaml --out story.html
```

Put the number of the text and of the runs into the sheet, then write titles and texts. All runs must read the same layer of the text.

Write numbers as names in braces, for example `{stanzas}`, `{chapter:2:turns}`, `{tie:X+Y}` or `{shared:TITLE}`. The program fills them from the runs and refuses a name that no run gives. It prints the list of names when it refuses. A number typed by hand is not checked, so avoid it.

The page is one file. It holds its fonts (Noto Sans Georgian for the page, Noto Serif Georgian for quotations, SIL Open Font License, text in `src/gtrdh/stories/fonts/OFL.txt`) and loads nothing from outside. An existing file is never overwritten.

## Rights

A quotation has at most 90 letters and never more than the rights record of its text allows. This holds for the other texts of the corpus too. If the record of any text that a run read does not let numbers leave the program, `story write` refuses. `--private` writes a copy for your own use, and the page says so. Do not publish such a copy.

## What to keep in mind

- `verse` is an experimental method. See [verse](../methodology/verse.md).
- Names are counted where they are written. Pronouns are not resolved. Headings of a poem are left out, because they may come from an editor.
- Two names in one paragraph are not a meeting. Say so on the page.
- Nearness in style is not authorship. Genre, time and an editor act on it too.
- A shared passage says nothing about who took it from whom.
- A word such as "tear" is a word. The page must not present it as a measure of feeling.
- Say which edition the text comes from. Numbers of stanzas differ between editions.
