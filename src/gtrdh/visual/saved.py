"""Views and stories in the database. A change is a new version that names the old one; both keep pointing to the same runs."""
from psycopg.types.json import Jsonb

from ..runs import Refused, agent
from . import spec


def _save(conn, table: str, column: str, title: str, body: dict, runs, *, by: str, replaces: int | None, also=None) -> int:
    if not (by or "").strip():
        raise Refused("Say who does this: --by NAME, or set GTRDH_BY")
    if replaces is not None:
        if conn.execute(f"SELECT 1 FROM {table} WHERE id=%s", (replaces,)).fetchone() is None:
            raise Refused(f"There is no saved version {replaces}")
        if newer := conn.execute(f"SELECT id FROM {table} WHERE replaces_id=%s", (replaces,)).fetchone():
            raise Refused(f"Version {replaces} was already changed: the newer one is {newer[0]}")
    with conn.transaction():
        n = conn.execute(f"INSERT INTO {table} (title, {column}, replaces_id, created_by) VALUES (%s,%s,%s,%s) RETURNING id", (title, Jsonb(body), replaces, agent(conn, by))).fetchone()[0]
        for r in sorted(set(runs)):
            conn.execute(f"INSERT INTO {table}_run VALUES (%s,%s)", (n, r))
        if also:
            also(n)                                # kept together or not at all
    conn.commit()
    return n


def save_view(conn, view: spec.View, *, by: str, replaces=None) -> int:
    spec.check(conn, view)
    return _save(conn, "visualization", "spec", view.title, view.model_dump(), view.runs + (view.beside.runs if view.beside else []), by=by, replaces=replaces)


def save_story(conn, story: spec.Story, *, by: str, replaces=None, also=None) -> int:
    if story.proposal is not None and also is None and (replaces is None or _get(conn, "visual_story", "body", replaces)["body"].get("proposal") != story.proposal):
        raise Refused("A story that grew out of a proposal is saved from the review of that proposal")
    spec.check_story(conn, story)
    runs = [r for v in spec.views_of(conn, story) if v for r in v.runs]
    return _save(conn, "visual_story", "body", story.title, story.model_dump(), runs, by=by, replaces=replaces, also=also)


def _get(conn, table, column, n):
    row = conn.execute(f"SELECT t.id, t.title, t.{column}, t.replaces_id, a.preferred_name, t.created_at, (SELECT id FROM {table} x WHERE x.replaces_id=t.id) FROM {table} t JOIN agent a ON a.id=t.created_by WHERE t.id=%s", (n,)).fetchone()
    if row is None:
        raise Refused(f"There is no saved {'view' if table == 'visualization' else 'story'} {n}")
    return dict(zip(("id", "title", "body", "replaces", "by", "at", "newer"), row))


def view(conn, n: int) -> dict:
    x = _get(conn, "visualization", "spec", n)
    return {**x, "view": spec.View.model_validate(x.pop("body"))}


def story(conn, n: int) -> dict:
    x = _get(conn, "visual_story", "body", n)
    return {**x, "story": spec.Story.model_validate(x.pop("body"))}


def listing(conn) -> dict:
    """The newest version of each view and story."""
    q = """SELECT t.id, t.title, t.{c}, a.preferred_name, t.created_at, (WITH RECURSIVE v(id) AS (SELECT t.replaces_id UNION SELECT x.replaces_id FROM {t} x JOIN v ON x.id=v.id) SELECT array_agg(id ORDER BY id DESC) FROM v WHERE id IS NOT NULL)
           FROM {t} t JOIN agent a ON a.id=t.created_by WHERE NOT EXISTS (SELECT 1 FROM {t} x WHERE x.replaces_id=t.id) ORDER BY t.id DESC"""
    views = [{"id": i, "title": t, "form": s["form"], "runs": s["runs"], "by": by, "at": at, "earlier": old or []} for i, t, s, by, at, old in conn.execute(q.format(t="visualization", c="spec"))]
    stories = [{"id": i, "title": t, "question": s["question"], "sections": len(s["sections"]), "by": by, "at": at, "earlier": old or []} for i, t, s, by, at, old in conn.execute(q.format(t="visual_story", c="body"))]
    return {"views": views, "stories": stories}
