# Themes, motifs and shared passages

What the numbers mean and how they were tested: [methodology](../methodology/themes-and-shared-passages.md).

## Your own themes and motifs

```sh
gtrdh theme template > themes.yaml                       # fill in: words, period, how you chose them
gtrdh theme add themes.yaml                              # prints the number of the list
gtrdh analyse themes --corpus NAME --set list=12         # all texts, by period
gtrdh analyse themes --documents 51 --set list=12        # one text, by chapter
gtrdh analyse themes --documents 51 --set list=12 --set characters=7   # with a register of characters
gtrdh analyse themes --corpus NAME --set list=12 --set label=genre     # by genre
```

A star stands for any ending: `სიკვდილ*`. Exceptions go into `not`. A list is never changed; a better one gets a new number, so old results stay repeatable. Read the places before you count on them: `ვარდ*` also finds names such as ვარდანი.

## Topics

```sh
gtrdh analyse topics --corpus NAME --set topics=12
gtrdh analyse topics --corpus NAME --set topics=12 --set model=lda
```

Look at `remark` first. `weak` and `one author` topics say little about the corpus. Then read the stretches given with each topic before you name it.

## Shared passages

```sh
gtrdh analyse reuse --corpus NAME                        # every text with every other
gtrdh link show 616 --document 51 --limit 20             # passages side by side
gtrdh link keep 616 3 7 --by "Name"                      # take rows 3 and 7 into the collection
gtrdh link review 4 confirmed --class demonstrable_borrowing --direction b_from_a --note "why" --by "Name"
gtrdh link list --document 51
```

A link found by the program stays `proposed` until a person decides. A direction needs a reason in `--note`.
