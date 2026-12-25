"""The commands printed in the README and the guide work on the sample that ships with the repository."""
import json
import re
from pathlib import Path

import pytest

from gtrdh import cli

ROOT = Path(__file__).parents[2]


@pytest.mark.db
def test_the_sample_can_be_imported_and_printed(dsn, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GTRDH_DSN", dsn)
    monkeypatch.setenv("GTRDH_STORE", str(tmp_path / "store"))
    s = ROOT / "data/sample"
    assert cli.main(["import", str(s / "sample.txt"), "--record", str(s / "sample.yaml"), "--by", "Tester", "--json"]) == 0
    doc = str(json.loads(capsys.readouterr().out)["document_id"])
    assert cli.main(["text", doc, "--start", "0", "--end", "3"]) == 0
    assert capsys.readouterr().out == "ეს \n"


def test_every_command_in_the_documents_exists():
    commands = set(cli.parser()._subparsers._group_actions[0].choices)
    for f in [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *(ROOT / "docs").rglob("*.md")]:
        for block in re.findall(r"`gtrdh ([a-z]+)|^gtrdh ([a-z]+)", f.read_text(encoding="utf-8"), re.M):
            assert (block[0] or block[1]) in commands, (f.name, block)
