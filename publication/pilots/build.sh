#!/bin/sh
# Puts each page together with the shared engine, the letters and its own data
cd "$(dirname "$0")"; for p in network style words reuse; do [ -f $p/index.html ] && cp core.css core.js $p/ && mkdir -p $p/fonts && cp fonts/*.woff2 $p/fonts/ && cp data/$p.json $p/data.json; done; true
