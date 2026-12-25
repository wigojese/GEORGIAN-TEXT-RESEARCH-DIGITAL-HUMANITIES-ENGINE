# Visual stories

A visual story is a web page to scroll through. It shows one work through pictures that change as the reader goes on, and it ends with a part to explore. The program supplies the data, the drawing and the numbers. A person writes the words and decides what the story is about.

## Two kinds

| Kind | For | Runs it needs | May add | Scenes |
|---|---|---|---|---|
| `verse` | poems in shairi with stanzas | `verse` | `characters`, `themes` | order, kinds, borders, rhyme, names, only, words, skin |
| `voices` | prose with dialogue | `speech`, `narrative` | `characters`, `themes` | all, chapter:N, sentences, names, words |

In `verse` a line of the poem is a thread. A word is a piece of it, as long as its syllables. Words with an odd number of syllables are light, words with an even number are dark, so high and low shairi can be told apart before anything is sorted.

In `voices` the page is the work itself. Every word is a bar as long as its letters. Words said aloud, and words of the list of themes, can be read. The notes stand in the margin beside a chapter: `chapter:N` beside that chapter, every other scene where `at: N` says, or else beside the chapter of the note before.

## Steps

```sh
gtrdh analyse verse --documents 1 --by "Your name"
gtrdh story template verse > story.yaml
gtrdh story write story.yaml --out story.html
```

Put the number of the text and of the runs into the sheet, then write titles and texts. All runs must read the same layer of the same text.

Write numbers as names in braces, for example `{stanzas}` or `{chapter:2:turns}`. The program fills them from the runs and refuses a name that no run gives. It prints the list of names when it refuses. A number typed by hand is not checked, so avoid it.

The page is one file. It holds its fonts (Noto Serif Georgian and Noto Sans Georgian, SIL Open Font License, text in `src/gtrdh/stories/fonts/OFL.txt`) and loads nothing from outside. An existing file is never overwritten.

## Rights

A page shows the first line of every stanza, or the opening of every paragraph and single words of the lists, up to 90 letters and never more than the rights record allows. If the record does not let numbers leave the program, `story write` refuses. `--private` writes a copy for your own use, and the page says so. Do not publish such a copy.

## What to keep in mind

- `verse` is an experimental method. See [verse](../methodology/verse.md).
- `voices` rests on the recognition of speech by signs. In a text without dashes and quotation marks everything looks silent.
- Names are counted where they are written. Pronouns are not resolved.
- A word such as "tear" is a word. The page must not present it as a measure of feeling.
- Say which edition the text comes from. Numbers of stanzas differ between editions.
