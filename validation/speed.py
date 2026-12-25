"""Time and memory for corpora of growing size. Usage: GTRDH_ADMIN_DSN=dbname=postgres speed.py texts.json out-directory number-of-texts...

Texts of 5,000 words are cut from the given ones and dealt into made-up "works", each text used as often as needed with every fifth word drawn anew,
so that shared passages do not flood the search. A fresh database is made for each size and dropped at the end.
"""
import csv
import json
import os
import resource
import sys
import tempfile
import time
import uuid
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import psycopg

from gtrdh import db, importer, preprocess, study
from gtrdh.metadata import ImportRecord
from gtrdh.store import FileStore

LENGTH, WORKERS = 5000, 4


def bring_in(job):
    dsn, folder, part = job
    with db.connect(dsn) as c:
        out = []
        for i, author, body in part:
            f = Path(folder) / f"{i}.txt"
            f.write_text(body, encoding="utf-8")
            r = importer.import_file(c, FileStore(Path(folder) / "store"), f, ImportRecord.model_validate({"metadata": {"title": {"status": "known", "value": f"T{i}", "source": "speed test"}}, "rights": {"basis": "speed test", "checked_on": "2026-12-25", "may_store": True}}), by="speed test")
            preprocess.tokenize_document(c, r.document_id, "new", by="speed test")
            out.append((r.document_id, author))
        return out


def analysis(job):
    dsn, code, params = job
    with db.connect(dsn) as c:
        t = time.time()
        study.analyse(c, code, by="speed test", corpus="all", params=params)
        return round(time.time() - t, 1), round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)


def measure(words, n, admin):
    name, rows, rng = f"gtrdh_speed_{uuid.uuid4().hex[:6]}", [], np.random.default_rng(1)
    pool_words = np.array([w for t in words for w in t], dtype=object)
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f'CREATE DATABASE "{name}"')
    dsn = f"dbname={name}"
    say = lambda step, s, mb: (rows.append({"texts": n, "words": n * LENGTH, "step": step, "seconds": s, "memory_mb": mb}), print(n, step, s, "s", mb or "", flush=True))
    try:
        with db.connect(dsn) as c:
            db.migrate(c)
        made = []
        for i in range(n):
            a = int(rng.integers(0, len(pool_words) - LENGTH))
            w = pool_words[a:a + LENGTH].copy()
            new = rng.random(LENGTH) < 0.2
            w[new] = pool_words[rng.integers(0, len(pool_words), int(new.sum()))]
            made.append((i, f"A{i % 40}", "\n\n".join(" ".join(w[k:k + 100][j:j + 12]) + "." for k in range(0, LENGTH, 100) for j in range(0, 100, 12))))
        with tempfile.TemporaryDirectory() as folder, ProcessPoolExecutor(WORKERS) as pool:
            t = time.time()
            ids = [x for part in pool.map(bring_in, [(dsn, folder, made[k::WORKERS]) for k in range(WORKERS)]) for x in part]
            say(f"import and word division, {WORKERS} at once", round(time.time() - t, 1), None)
        with db.connect(dsn) as c:
            c.autocommit = True
            c.execute("ANALYZE")
            size = c.execute("SELECT pg_database_size(current_database())/1048576").fetchone()[0]
            c.autocommit = False
            study.corpus_create(c, "all", purpose="speed", sampling_frame="made up")
            for d, author in ids:
                study.corpus_add(c, "all", d, role="reference", labels={"author": author})
            study.corpus_freeze(c, "all")
        say("size of the database, MB", None, int(size))
        for code, params in (("words", {}), ("lexis", {}), ("word", {"word": "და"}), ("style", {}), ("keywords", {"label": "author", "target": "A1"}), ("topics", {}), ("reuse", {})):
            with ProcessPoolExecutor(1) as one:        # a new process each time, so that memory is measured apart
                try:
                    s, mb = one.submit(analysis, (dsn, code, params)).result(timeout=1200)
                except Exception as e:
                    s, mb = None, None
                    print(code, type(e).__name__, str(e)[:200])
            say(code, s, mb)
    finally:
        with psycopg.connect(admin, autocommit=True) as c:
            c.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
    return rows


if __name__ == "__main__":
    import re
    words = [re.findall("[ა-ჰ]+", t["text"]) for t in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")) if t["period"] == "new"]
    rows = [r for n in sys.argv[3:] for r in measure(words, int(n), os.environ.get("GTRDH_ADMIN_DSN", "dbname=postgres"))]
    with open(Path(sys.argv[2]) / "speed.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
