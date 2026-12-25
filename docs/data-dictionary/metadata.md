# Metadata of a text

`gtrdh metadata template` prints the form. The list of fields and their meaning is in [`src/gtrdh/metadata.py`](../../src/gtrdh/metadata.py).

## A field

| Key | Meaning |
|---|---|
| `status` | `known`, `uncertain`, `disputed`, `unknown` (looked for, not known), `not_applicable`. A field left out was not looked at |
| `value` | as the source says it |
| `source` | where it was read. Required with every value |
| `certainty` | for `uncertain`: `probable` or `possible` |
| `from`, `to` | years, for dates |
| `statements` | for `disputed`: two or more values, each with its source |

A new statement never deletes the old one. `show` lists the latest; the earlier ones stay in the table `assertion`.

## Rights

Everything not allowed is refused.

| Key | Allows |
|---|---|
| `may_store` | import at all |
| `may_show_full`, `snippet_chars` | printing the text, or passages up to a length |
| `may_export_text`, `may_export_derived` | giving out the text, or counts made from it |
| `may_send_external` | sending passages to a language model or another service |
| `may_train` | training a model |
| `commercial_use` | commercial use |

`basis` says where the terms were read and `checked_on` when. At present `import` and `text` enforce the first two rows. The others are stored for the modules that will need them.

## Text layers

| Layer | Content |
|---|---|
| `diplomatic/default` | the text as the source has it |
| `diplomatic/as_encoded` | the codes of an old font, if there was one |
| `corrected/editor` | the editor's reading in TEI |
| `normalized/PROFILE@VERSION:SOURCE` | a normalized layer: which profile, made from which layer; spelling kept |
| `analytical/PROFILE@VERSION:SOURCE` | the same for a search layer; spelling folded together |

Positions count Unicode characters from 0; the end is not included.
