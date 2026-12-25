"""The skill may only promise what exists: valid format, working links, real commands, works that were read."""
import re
from pathlib import Path

import pytest
import yaml

from gtrdh import __version__, cli, study

ROOT = Path(__file__).parents[2]
SKILL = ROOT / ".claude/skills/georgian-text-research"
FILES = sorted(SKILL.rglob("*.md"))
WORKFLOWS = ["analyze-single-text", "compare-texts", "authorship-research", "character-network", "narrative-structure", "historical-language-analysis", "literary-periods",
             "intertextuality-research", "manuscript-comparison", "scientific-report"]
REFERENCES = ["research-methodology", "georgian-linguistics", "versification", "stylometry", "narratology", "textual-criticism", "digital-humanities", "corpus-resources", "statistical-methods",
              "scientific-validation", "citation-policy"]


def text(p):
    return p.read_text(encoding="utf-8")


def frontmatter():
    s = text(SKILL / "SKILL.md")
    assert s.startswith("---\n")
    head, body = s[4:].split("\n---\n", 1)
    return yaml.safe_load(head), body


def test_frontmatter_follows_the_format():
    head, body = frontmatter()
    assert head["name"] == SKILL.name and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", head["name"]) and len(head["name"]) <= 64
    d = head["description"]
    assert d.startswith("Use when") and len(d) <= 1024 and not re.search("[<>]", d)
    assert set(head) <= {"name", "description"}
    assert len(body.splitlines()) < 500


@pytest.mark.parametrize("name", [f"workflows/{w}.md" for w in WORKFLOWS] + [f"references/{r}.md" for r in REFERENCES] + ["workflows/examples.md"])
def test_every_file_exists_and_is_reached_from_the_skill(name):
    assert (SKILL / name).is_file() and f"({name})" in text(SKILL / "SKILL.md")


def test_links_resolve():
    for f in FILES:
        for target in re.findall(r"\]\(([^)#]+)", text(f)):
            if "://" not in target:
                assert (f.parent / target).exists(), (f.name, target)


def test_named_commands_and_options_exist():
    sub = cli.parser()._subparsers._group_actions[0].choices
    found = 0
    for f in FILES:
        for line in re.findall(r"`gtrdh ([a-z][^`\n]*)`", text(f)):
            words = line.split()
            assert words[0] in sub, (f.name, line)
            p = sub[words[0]]
            if words[0] in ("metadata", "corpus", "run") and len(words) > 1:
                p = p._subparsers._group_actions[0].choices[words[1]]
            known = {o for a in p._actions for o in a.option_strings}
            for o in re.findall(r"(?<!\S)--[a-z-]+", line.split("#")[0]):
                assert o in known, (f.name, line)
            found += 1
    assert found > 10


def test_the_skill_describes_this_version_and_all_analyses():
    s = text(SKILL / "SKILL.md")
    assert f"Version {__version__} " in s
    for name in study.ANALYSES:
        assert re.search(rf"`gtrdh analyse [^`]*\b{name}\b|`{name}`", s), name


def test_only_works_that_were_read_are_cited():
    bib = dict(re.findall(r"@\w+\{([\w-]+),.*?note = \{Status: ([A-Z ,]+)", text(ROOT / "docs/bibliography/gtr-dh.bib"), re.S))
    assert len(bib) == 229
    cited = {(f.name, k) for f in FILES for k in re.findall(r"\[@([\w-]+)", text(f))}
    assert len({k for _, k in cited}) > 25
    for f, k in cited:
        assert bib.get(k, "").startswith(("READ", "ABSTRACT READ")), (f, k, bib.get(k))
        if bib[k].startswith("ABSTRACT"):
            assert re.search(rf"\[@{k}, abstract\]", text(SKILL / "references" / f) if (SKILL / "references" / f).exists() else text(SKILL / "workflows" / f)), (f, k)


def test_each_workflow_says_what_works_today():
    for w in WORKFLOWS:
        s = text(SKILL / f"workflows/{w}.md")
        for heading in ("## Can be done now", "## Needs a module that does not exist yet", "## Steps", "## Stop and ask a person", "## Report"):
            assert heading in s, (w, heading)
