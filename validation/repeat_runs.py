"""Do stored analyses give the same numbers again? Usage: GTRDH_DSN=... repeat_runs.py out-directory [runs per method]

Starts every repeat in a new process with another hash seed and one computing thread, so that neither may matter. Then the newest runs of
`authorship` and `keywords` are done with five other random seeds: the numbers may move, the conclusions should not.
"""
import csv
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg

CHILD = """
import json, os, sys, psycopg
from gtrdh import study
with psycopg.connect(os.environ["GTRDH_DSN"]) as c:
    o = study.repeat(c, int(sys.argv[1]), by="Validation")
    print(json.dumps({"same": o.same, "run": o.run_id}))
"""

OTHER_SEED = """
import json, os, sys, psycopg
from gtrdh import study
with psycopg.connect(os.environ["GTRDH_DSN"]) as c:
    p, vid = c.execute("SELECT parameters, corpus_version_id FROM analysis_run WHERE id=%s", (int(sys.argv[1]),)).fetchone()
    o = study.analyse(c, sys.argv[2], by="Validation", params=p["settings"], seed=int(sys.argv[3]), _repeat=([tuple(t) for t in p["targets"]], vid, None))
    print(json.dumps([o.facts["outcome"], o.facts["candidates"]] if sys.argv[2] == "authorship" else sorted(w["word"] for w in o.tables["keywords"] if w["p_adjusted"] < 0.05), ensure_ascii=False))
"""


def other_seed(job):
    return subprocess.run([sys.executable, "-c", OTHER_SEED, *map(str, job)], capture_output=True, text=True, check=True, env=os.environ | {"OPENBLAS_NUM_THREADS": "1"}).stdout.strip()


def again(job):
    run, code, texts, k = job
    t = time.time()
    p = subprocess.run([sys.executable, "-c", CHILD, str(run)], capture_output=True, text=True, env=os.environ | {"PYTHONHASHSEED": str(1000 + k), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
    r = json.loads(p.stdout) if p.returncode == 0 else {"same": None, "run": None}
    return {"method": code, "run": run, "texts": texts, "repeated_as": r["run"], "same": r["same"], "seconds": round(time.time() - t, 1), "problem": p.stderr.strip().splitlines()[-1][:200] if p.returncode else ""}


if __name__ == "__main__":
    from gtrdh.study import ANALYSES
    most = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    with psycopg.connect(os.environ["GTRDH_DSN"]) as c:
        jobs = [(r, m, n) for r, m, n, k in c.execute("""SELECT id, code, n, row_number() OVER (PARTITION BY code ORDER BY id DESC) FROM (SELECT r.id, m.code, (SELECT count(*) FROM run_input i WHERE i.run_id=r.id) n
            FROM analysis_run r JOIN method m ON m.id=r.method_id WHERE r.status='succeeded' AND r.repeats_run_id IS NULL AND m.code = ANY(%s)) x""", (list(ANALYSES),)) if k <= most]
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(again, [(*j, k) for k, j in enumerate(sorted(jobs, key=lambda j: j[1]))]))
        newest = {j[1]: j[0] for j in reversed(jobs)}
        seeds = [(code, seed, pool.submit(other_seed, (newest[code], code, seed))) for code in ("authorship", "keywords") if code in newest for seed in range(1, 6)]
        by_seed = [(code, seed, json.loads(f.result())) for code, seed, f in seeds]
    for code, seed, r in by_seed:
        print(code, "seed", seed, r if code == "authorship" else f"{len(r)} words; in all five: {len(set.intersection(*(set(x) for c, _, x in by_seed if c == code)))}")
    with open(Path(sys.argv[1]) / "repeated-runs.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(*r.values())
    print(sum(r["same"] is True for r in rows), "of", len(rows), "the same")
