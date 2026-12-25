"""Shared fixtures. Test files are built here from short, own or public-domain wording."""
import os
import uuid
import zipfile

import pytest

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


@pytest.fixture
def make_docx(tmp_path):
    """Build a minimal .docx from raw body XML, so that fonts and styles are under the test's control."""
    def build(body, styles="", extra=None, name="t.docx"):
        path = tmp_path / name
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
            z.writestr("word/styles.xml", f"<w:styles {W}>{styles}</w:styles>")
            for part, content in (extra or {}).items():
                z.writestr(part, content)
        return path
    return build


@pytest.fixture(scope="session")
def dsn():
    """A fresh database per test session, dropped afterwards."""
    base = os.environ.get("GTRDH_TEST_DSN")
    if not base:
        pytest.skip("GTRDH_TEST_DSN is not set")
    import psycopg
    from psycopg.conninfo import make_conninfo

    from gtrdh import db
    name = f"gtrdh_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(base, autocommit=True) as c:
        c.execute(f'CREATE DATABASE "{name}"')
    target = make_conninfo(base, dbname=name)
    with db.connect(target) as c:
        db.migrate(c)
    yield target
    with psycopg.connect(base, autocommit=True) as c:
        c.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


@pytest.fixture
def conn(dsn):
    from gtrdh import db
    with db.connect(dsn) as c:
        yield c
        c.rollback()


@pytest.fixture
def store(tmp_path):
    from gtrdh.store import FileStore
    return FileStore(tmp_path / "store")


@pytest.fixture
def record():
    """A complete, permissive import record; tests change what they need."""
    return {
        "metadata": {"title": {"value": "სატესტო ტექსტი", "status": "known", "source": "test"}},
        "rights": {"basis": "written for the tests", "checked_on": "2026-12-25", "may_store": True},
    }
