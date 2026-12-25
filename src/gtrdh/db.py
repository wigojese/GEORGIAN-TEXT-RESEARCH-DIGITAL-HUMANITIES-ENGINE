"""Connection and migrations."""
import hashlib
import os
from pathlib import Path

import psycopg

HERE = Path(__file__).parent


def connect(dsn: str | None = None) -> psycopg.Connection:
    """GTRDH_DSN names the database. Passwords belong in ~/.pgpass, not in code or in the command."""
    return psycopg.connect(dsn or os.environ.get("GTRDH_DSN", "dbname=gtrdh"), application_name="gtrdh")


def migration_files() -> list[Path]:
    installed, checkout = HERE / "migrations", HERE.parent.parent / "migrations"
    return sorted((installed if installed.is_dir() else checkout).glob("[0-9]*.sql"))


def migrate(conn) -> list[str]:
    """Apply what is missing, each file in one transaction. A file that changed after it was applied is an error."""
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migration (name text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())")
    conn.commit()
    conn.execute("LOCK TABLE schema_migration IN EXCLUSIVE MODE")
    done = dict(conn.execute("SELECT name, sha256 FROM schema_migration").fetchall())
    files = migration_files()
    if not files:
        raise RuntimeError("No migration files found")
    applied = []
    for f in files:
        sql = f.read_text(encoding="utf-8")
        sha = hashlib.sha256(sql.encode()).hexdigest()
        if f.name in done:
            if done[f.name] != sha:
                raise RuntimeError(f"Migration {f.name} was changed after it was applied. Add a new migration instead")
            continue
        conn.execute(sql)
        conn.execute("INSERT INTO schema_migration (name, sha256) VALUES (%s, %s)", (f.name, sha))
        applied.append(f.name)
    conn.commit()
    return applied
