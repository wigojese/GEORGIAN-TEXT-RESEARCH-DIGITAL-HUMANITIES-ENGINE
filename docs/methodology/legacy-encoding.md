# Georgian typed with old fonts

Before Unicode, many Georgian texts were typed with fonts that draw Georgian letters over Latin key codes. The file says `leqsi`, the screen shows ლექსი. Read as it stands, such a file is Latin nonsense.

## Rules

1. Only fonts whose table was verified are decoded. At present that is AcadNusx.
2. The codes stay as the layer `diplomatic/as_encoded`. The readable text is the layer `diplomatic/default`, derived from it. One code gives one letter, so positions in both layers are equal.
3. Other fonts that look like the same family (LitNusx, other Acad fonts, Geo_ and similar) are reported as `legacy-font-unverified` and left as they are.
4. In DOC and DOCX the font of each run decides. It is often inherited from a style, so styles are followed.
5. A plain text file has no font. If its Latin words behave like encoded Georgian, `inspect` says so. A person confirms with `--legacy-acadnusx`.
6. Letters in the font that the table lacks stay unchanged and are counted as `legacy-unmapped-character`.

## The AcadNusx table

`a b g d e v z T i k l m n o p J r s t u f q R y S C c Z w W x j h` stand for
`ა ბ გ დ ე ვ ზ თ ი კ ლ მ ნ ო პ ჟ რ ს ტ უ ფ ქ ღ ყ შ ჩ ც ძ წ ჭ ხ ჯ ჰ`.
`Á` stands for ჲ; `` ` `` and `~` stand for the quotation marks „ and “.

## How the table was checked

No published table for this font was found, so the evidence is internal. Nine Word files that name AcadNusx (about 177,000 characters in all) were decoded. Between 51 and 73 percent of the different words in each file occur in the vocabulary of the two modern Georgian UD treebanks (23,173 forms). For the three files that were mostly in Unicode already the figure is 56 to 66 percent, so decoded text looks like ordinary Georgian. The files are private and are not in this repository.

Limits: the check covers modern prose. Rare signs outside the 36 above may exist in the font.

The warning for plain text files is a rule of thumb. It scored 0.58 to 0.66 for encoded Georgian and 0.00 to 0.03 for 31 English documents; the limit is 0.5. Other languages were not tried.
