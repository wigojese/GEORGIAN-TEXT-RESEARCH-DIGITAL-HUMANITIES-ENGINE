# Files a reader fills in

All are UTF-8. `template` commands print the first two ready to fill in; examples are in [the guide](../user-guides/narrative-and-characters.md).

A place is named by `from` (words of the text; line breaks do not matter), if needed `nth` (which occurrence), and `to`; or by `start` and `end`, positions in the text layer that is divided into words, counted from 0, the end not included.

## Marks (`gtrdh units add`)

| Field | Meaning |
|---|---|
| `scheme` | one of the schemes in the guide, or `own:NAME` |
| `guideline` | the rule by which the text was divided; required |
| `marks[].kind` | a label of the scheme |
| `marks[]` place | as above |
| `marks[].title`, `note`, `certainty`, `holder`, `level`, `story_order` | optional: name of the unit, reason, how sure, whose view, depth of the story, place in the order of events |

## Register (`gtrdh cast add`)

| Field | Meaning |
|---|---|
| `characters[].name` | nominative; text in brackets tells two persons of one name apart and is not searched |
| `characters[].forms` | other names and spellings, nominative |
| `characters[].titles` | titles and kinship words that mean this person throughout |
| `characters[].kind` | `character` (default), `historical_person`, `place`, `polity`, `institution` |
| `characters[].role`, `description` | free text |
| `relations[].from`, `to` | names from the list |
| `relations[].type` | family, marriage, friendship, love, alliance, rivalry, conflict, religious, military, patronage, subordination, authority, communication, unknown |
| `relations[].detail` | such as მამა: what `from` is to `to` |
| `relations[].passage`, `nth` | the words that state it; required |
| `relations[].certainty` | certain, probable (default), possible, disputed |
| `relations[].during`, `note` | when in the story it holds; remark |
| `ai` | if a language model proposed the relations: `model`, `provider`, `external`, `prompt` |

## Readings (`gtrdh reading apply`)

Tab-separated, from `gtrdh reading queue`. You may change `lemma`, `upos`, `feats` (as `Case=Nom|Number=Sing`), `decision` (`ok` or `changed`) and `reason`. Rows without a decision are skipped.

## Claim (`gtrdh claim add`)

| Field | Meaning |
|---|---|
| `statement`, `limitations`, `alternatives` | required |
| `kind` | inference, measurement, annotation |
| `category` | textual_passage, computational_measurement, scholarly_publication, multiple_independent_sources, statistical_inference, interpretative_hypothesis, unverified |
| `evidence[]` | `document` with a place; or `run` with `result` (name of a table); or `publication` (key of the bibliography) with `locator` |
| `evidence[].stance` | supports (default), contradicts, context |
| `supersedes` | number of an earlier claim |
| `ai` | as above |
