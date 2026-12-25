"""Pictures of a stored run as SVG files."""
from . import charts, study
from .runs import Refused


def lengths(conn, run_id: int) -> dict[int, int]:
    """Characters of each text of a run, so that places can be drawn on the whole text."""
    return dict(conn.execute("SELECT v.document_id, length(r.body) FROM run_input i JOIN representation r ON r.id=i.representation_id JOIN document_version v ON v.id=r.document_version_id WHERE i.run_id=%s", (run_id,)).fetchall())


def of_run(conn, run_id: int) -> list[charts.Figure]:
    row = conn.execute("SELECT m.code FROM analysis_run r JOIN method m ON m.id=r.method_id WHERE r.id=%s AND r.status='succeeded'", (run_id,)).fetchone()
    if row is None:
        raise Refused(f"Run {run_id} is not a finished analysis")
    return charts.figures(row[0], study._results(conn, run_id), lengths(conn, run_id))


def write(conn, run_id: int, path, name: str | None = None):
    figs = of_run(conn, run_id)
    if not figs:
        raise Refused(f"Run {run_id} has no picture: its results are a list to read")
    fig = next((f for f in figs if f.id == name), None) if name else figs[0]
    if fig is None:
        raise Refused(f"Run {run_id} has these pictures: {', '.join(f.id for f in figs)}")
    if closed := study.closed_documents(conn, run_id):
        raise Refused(f"The rights record does not allow the export of derived data for document(s) {', '.join(map(str, closed))}")
    with open(path, "x", encoding="utf-8") as f:
        f.write(fig.svg)
