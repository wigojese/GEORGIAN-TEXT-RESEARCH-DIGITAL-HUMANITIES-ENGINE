"""Largest difference between our distances and those of the R package stylo on the same table. Usage: against_stylo.py texts.json"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from gtrdh.analysis import stylometry as st
from known_authors import load

R = """suppressMessages(library(stylo)); d <- commandArgs(TRUE)[1]; x <- as.matrix(read.csv(file.path(d, "x.csv"), header=FALSE)); rownames(x) <- 1:nrow(x)
f <- list(delta=dist.delta, "cosine-delta"=dist.wurzburg, eder=dist.eder, "quadratic-delta"=dist.argamon, manhattan=function(x) dist(x, "manhattan"))
for (n in names(f)) write.table(format(as.matrix(f[[n]](x)), digits=17), file.path(d, paste0(n, ".csv")), sep=",", row.names=FALSE, col.names=FALSE, quote=FALSE)"""

if __name__ == "__main__":
    texts = load(sys.argv[1])
    print("features,texts,distance,largest_difference,largest_distance")
    for kind, n, top in (("words", 1, 200), ("characters", 3, 2000)):
        x = st.Table.build([st.features(w, kind, n) for _, w in texts], top).values
        with tempfile.TemporaryDirectory() as d:
            np.savetxt(Path(d) / "x.csv", x, delimiter=",", fmt="%.17g")
            subprocess.run(["Rscript", "-e", R, d], check=True)
            for m in st.METRICS:
                theirs = np.loadtxt(Path(d) / f"{m}.csv", delimiter=",")
                print(f"{kind}:{n}:{top},{len(x)},{m},{np.abs(st.distances(x, m) - theirs).max():.1e},{theirs.max():.4g}")
