import os
import subprocess

import pytest
from pydantic import ValidationError

from gtrdh import guard
from gtrdh.metadata import FIELDS, ImportRecord, template
from gtrdh.store import FileStore, StoreError


def test_all_fields_of_the_specification_exist():
    assert len(FIELDS) == 31 and {"attributed_author", "manuscript_witnesses", "transcription_type", "rights_holder"} <= set(FIELDS)


def test_every_field_can_be_unknown(record):
    record["metadata"] |= {f: {"status": "unknown"} for f in FIELDS if f != "title"}
    r = ImportRecord.model_validate(record)
    assert r.metadata["author"].value is None and r.metadata["author"].certainty == "unknown"


def test_a_known_value_needs_a_source(record):
    record["metadata"]["author"] = {"value": "X", "status": "known"}
    with pytest.raises(ValidationError, match="source"):
        ImportRecord.model_validate(record)


def test_unknown_must_not_carry_a_value(record):
    record["metadata"]["author"] = {"value": "X", "status": "unknown"}
    with pytest.raises(ValidationError):
        ImportRecord.model_validate(record)


def test_disputed_needs_two_statements(record):
    one = {"value": "A", "source": "s1"}
    record["metadata"]["author"] = {"status": "disputed", "statements": [one]}
    with pytest.raises(ValidationError, match="two"):
        ImportRecord.model_validate(record)
    record["metadata"]["author"]["statements"].append({"value": "B", "source": "s2"})
    assert len(ImportRecord.model_validate(record).metadata["author"].statements) == 2


def test_dates_are_ranges_with_the_wording_kept(record):
    record["metadata"]["composition_date"] = {"value": "XII-XIII", "status": "uncertain", "source": "s", "from": 1100, "to": 1300}
    f = ImportRecord.model_validate(record).metadata["composition_date"]
    assert (f.date_from, f.date_to, f.certainty) == (1100, 1300, "possible")
    record["metadata"]["composition_date"]["to"] = 1000
    with pytest.raises(ValidationError):
        ImportRecord.model_validate(record)


def test_unknown_field_name_is_an_error(record):
    record["metadata"]["autor"] = {"status": "unknown"}
    with pytest.raises(ValidationError, match="autor"):
        ImportRecord.model_validate(record)


def test_rights_default_to_no(record):
    r = ImportRecord.model_validate(record).rights
    assert not any([r.may_show_full, r.may_export_text, r.may_send_external, r.may_train, r.commercial_use]) and r.snippet_chars == 0


def test_template_is_loadable_and_lists_every_field():
    import yaml
    d = yaml.safe_load(template())
    assert set(d["metadata"]) == set(FIELDS)


def test_store_is_write_once(tmp_path):
    s = FileStore(tmp_path / "s")
    a = s.put(b"abc")
    assert s.put(b"abc") == a and s.read(a.sha256) == b"abc"
    assert not os.stat(s.path(a.sha256)).st_mode & 0o222


def test_store_notices_changed_bytes(tmp_path):
    s = FileStore(tmp_path / "s")
    a = s.put(b"abc")
    p = s.path(a.sha256)
    p.chmod(0o644)
    p.write_bytes(b"abX")
    with pytest.raises(StoreError, match="changed"):
        s.read(a.sha256)
    with pytest.raises(StoreError, match="changed"):
        s.put(b"abc")


def test_store_rejects_a_path_as_a_hash(tmp_path):
    with pytest.raises(StoreError):
        FileStore(tmp_path).path("../../etc/passwd")


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    def stage(name, content):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content if isinstance(content, bytes) else content.encode())
        subprocess.run(["git", "-C", str(tmp_path), "add", "-f", name], check=True)
        return [f"{f.path}: {f.reason}" for f in guard.check(tmp_path, staged=True)]
    return stage


def test_guard_blocks_data_keys_books_and_large_files(repo):
    assert repo("src/ok.py", "x = 1") == []
    assert len(repo("data/raw/a.txt", "ა")) == 1
    assert len(repo("data/sample/a.txt", "ა")) == 1
    assert len(repo("notes/book.pdf", b"%PDF")) == 2
    assert len(repo("a.py", "k = 'sk-ant-" + "a" * 40 + "'")) == 3
    assert len(repo("big.txt", b"x" * 1_100_000)) == 4
    assert len(repo(".env", "A=1")) == 5


def test_guard_reads_the_staged_content_not_the_working_copy(repo, tmp_path):
    repo("a.py", "k = 'sk-ant-" + "a" * 40 + "'")
    (tmp_path / "a.py").write_text("clean")
    assert len(guard.check(tmp_path, staged=True)) == 1
