#!/bin/sh
cd "$(dirname "$0")"; for p in style network words reuse; do [ -f $p/index.html ] && cp base.css core.js d3.min.js $p/ && cp data/$p.json $p/data.json; done; true
