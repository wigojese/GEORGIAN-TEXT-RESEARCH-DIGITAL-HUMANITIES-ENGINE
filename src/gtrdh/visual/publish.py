"""A story, or views side by side, as a folder of files that opens without the program and the database."""
import json
import shutil
from html import escape
from pathlib import Path

from .. import study
from ..runs import Refused
from . import adapters, registry, spec

STATIC = Path(__file__).parent / "static"
DESK = {"studio.js", "editor.js", "export.js"}      # the workshop stays in the program
PAGE = """<!DOCTYPE html>
<html lang="ka"><head><meta charset="utf-8"><title>{title}</title>
<meta name="claude:search" content="{about}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="visual.css"></head>
<body class="alone"><main id="main"><p class="wait">იტვირთება</p></main><script type="module" src="alone.js"></script></body></html>
"""


def opened(conn, story: spec.Story) -> tuple[dict, dict]:
    """The story with its saved views written out, and the data by the numbers of the runs."""
    got, body = spec.check_story(conn, story), story.model_dump()
    for s, v in zip((body["opening"], *body["sections"]), spec.views_of(conn, story)):
        s["view"] = v and v.model_dump()
    body["sections"] = [s for s in body["sections"] if not s["hidden"]]
    return body, got


def bundle(conn, *, story: spec.Story | None = None, views: list[spec.View] = (), private=False) -> dict:
    """Everything the page reads. Quotations are cut to what the rights record allows, unless the copy is for the owner alone."""
    if story:
        body, got = opened(conn, story)
    else:
        got, body = {}, None
        views = [x for v in views for x in (v.model_copy(update={"beside": None}), v.beside) if x]
        for v in views:
            key = "-".join(map(str, v.runs))
            got[key] = spec.check(conn, v, got.get(key))
    if not got:
        raise Refused("There is nothing to show: name a view")
    closed = sorted({d for g in got.values() for n in g["runs"] for d in study.closed_documents(conn, n)})
    if closed and not private:
        raise Refused(f"The rights record does not allow the export of derived data for document(s) {', '.join(map(str, closed))}")
    texts = {}
    for g in got.values():
        wanted = adapters.places(g)
        for i in range(0, len(wanted), 400):
            for x in adapters.passages(conn, wanted[i:i + 400], own_copies=private):
                texts[f"{x['document']}:{x['start']}:{x['end']}"] = [x["title"], x["from"], x["text"]]
    return {"catalogue": registry.catalogue(), "story": body, "views": [v.model_dump() for v in views], "data": got, "passages": texts, "private": private}


def write(conn, out: Path, *, story=None, views=(), private=False) -> list[Path]:
    out = Path(out)
    data = bundle(conn, story=story, views=list(views), private=private)
    if out.exists() and any(out.iterdir()):
        raise Refused(f"The folder {out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    title = story.title if story else views[0].title
    (out / "index.html").write_text(PAGE.format(title=escape(title), about=escape(story.question if story else views[0].question or title, quote=True)), encoding="utf-8")
    (out / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf-8")
    for f in STATIC.iterdir():
        if f.is_file() and f.name not in DESK:
            shutil.copy(f, out / f.name)
    return sorted(out.iterdir())
