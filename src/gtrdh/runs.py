"""Every computation is a recorded run: question, method with its limits, input, parameters, software, result or error."""
import platform
from contextlib import contextmanager
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version

import psycopg
from psycopg.types.json import Jsonb

from . import __version__


class Refused(Exception):
    """The request cannot be carried out as it stands. The message says why."""


@dataclass(frozen=True)
class Method:
    code: str
    version: str
    name: str
    maturity: str                      # experimental, tested, validated
    question: str
    variables: str
    assumptions: str
    confounders: str
    limits: str

    @property
    def card(self) -> dict:
        return {k: getattr(self, k) for k in ("question", "variables", "assumptions", "confounders", "limits")}


@dataclass
class Run:
    conn: psycopg.Connection
    id: int
    warnings: list[str] = field(default_factory=list)
    notes: dict = field(default_factory=dict)      # facts learned while running, added to the parameters

    def result(self, kind: str, *, origin="B_measurement", metric=None, value=None, low=None, high=None, payload=None, representation=None, start=None, end=None):
        self.conn.execute("INSERT INTO run_result (run_id, origin, kind, representation_id, start_pos, end_pos, metric, value, ci_low, ci_high, payload) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.id, origin, kind, representation, start, end, metric, value, low, high, None if payload is None else Jsonb(payload)))


def agent(conn, name: str, kind="person") -> int:
    row = conn.execute("SELECT id FROM agent WHERE preferred_name=%s AND kind=%s ORDER BY id LIMIT 1", (name, kind)).fetchone()
    return row[0] if row else conn.execute("INSERT INTO agent (kind, preferred_name) VALUES (%s,%s) RETURNING id", (kind, name)).fetchone()[0]


def environment(packages) -> dict:
    out = {"gtrdh": __version__, "python": platform.python_version()}
    for p in packages:
        try:
            out[p] = version(p)
        except PackageNotFoundError:
            out[p] = "unknown"
    return out


@contextmanager
def recorded(conn, method: Method, question: str, *, by: str, parameters=None, inputs=(), corpus_version=None, seed=None, model_id=None, repeats=None, packages=("psycopg",)):
    """The run is written first, so a failure stays visible. Everything done inside is one transaction."""
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    try:
        conn.execute("INSERT INTO method (code, version, name, maturity, card) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", (method.code, method.version, method.name, method.maturity, Jsonb(method.card)))
        run_id = conn.execute("INSERT INTO analysis_run (method_id, model_id, question, corpus_version_id, repeats_run_id, parameters, environment, random_seed, started_by)"
                              " SELECT id, %s, %s, %s, %s, %s, %s, %s, %s FROM method WHERE code=%s AND version=%s RETURNING id",
                              (model_id, question, corpus_version, repeats, Jsonb(parameters or {}), Jsonb(environment(packages)), seed, agent(conn, by), method.code, method.version)).fetchone()[0]
        for r in inputs:
            conn.execute("INSERT INTO run_input (run_id, representation_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (run_id, r))
        conn.commit()
    except psycopg.errors.RaiseException as e:
        conn.rollback()
        raise Refused(e.diag.message_primary) from e
    run = Run(conn, run_id)
    try:
        yield run
        extra = {**run.notes, **({"warnings": run.warnings} if run.warnings else {})}
        conn.execute("UPDATE analysis_run SET status='succeeded', finished_at=clock_timestamp(), parameters = parameters || %s WHERE id=%s", (Jsonb(extra), run_id))
        conn.commit()
    except BaseException as e:
        conn.rollback()
        conn.execute("UPDATE analysis_run SET status='failed', error=%s, finished_at=clock_timestamp() WHERE id=%s", (f"{type(e).__name__}: {e}", run_id))
        conn.commit()
        raise
