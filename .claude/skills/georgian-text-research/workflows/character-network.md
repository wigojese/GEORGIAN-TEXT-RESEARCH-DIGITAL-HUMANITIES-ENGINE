# Analyze a character network

## Can be done now

- `gtrdh analyse names --corpus NAME --disputed ID` proposes names, `gtrdh cast template ID` turns them into a register to correct, `gtrdh cast add ID FILE` finds all places
- `gtrdh analyse characters --documents ID` for places, turns and change through the chapters; read how many turns have no speaker
- `gtrdh analyse kinship --documents ID` for passages that may state a family relation; `gtrdh cast relations ID` for the relations entered
- `gtrdh analyse network --documents ID` for two definitions of "together", chance and stability

## Needs a module that does not exist yet

Pronouns, omitted subjects and descriptions such as "the girl" are not resolved, so counts are lower limits. Kinds of relations are not recognised; a person states them with a passage.

## Steps

1. Define a character: named persons only, or also groups, God, the dead, animals? Give the rule.
2. List characters with all forms of their names: name, title, kinship, epithet, pronoun. In Georgian chronicles and saints' lives titles (მეფე, მამაჲ) move between persons; decide by passage.
3. Define the link. Appearing together, talking, mentioning, acting on someone and belonging together are different links [@net-labatut-2019]. Appearing together is not friendship.
4. Define the unit (scene, chapter, episode). The choice changes the network [@net-labatut-2019]; do it with two units and compare (`order_agreement` in the result). If the order turns round, there is no order to report.
5. Record each link with type, direction, passage and unit. In Genesis, Sarah and Hagar are in conflict without talking, so a network of talks alone misses it [@net-labatut-2019].
6. Look at the table before any measure. Under about fifteen characters a table usually says more than a graph.
7. If measures are needed, choose them by the question and show how stable the order is: [statistical methods](../references/statistical-methods.md).

## Stop and ask a person

- two names may be one person
- relations rest on religious or historical knowledge outside the text
- the result will be read as a statement about real persons

## Report

Definitions of character, link and unit; table with passages; network only if it adds something; effect of the other unit; doubtful identifications.
