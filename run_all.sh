#!/usr/bin/env bash
# Reproduce every number in this repo, in order.
set -euo pipefail
cd "$(dirname "$0")"

echo "== A1: build corpus (downloads FLORES-200, ~25 MB) =="
python3 partA/corpus/prepare_corpus.py --out partA/corpus/data --raw partA/corpus/raw

echo "== A2: audit experiments =="
( cd partA && python3 audit_experiments.py )   # skips cleanly if starter_kit/ is absent

echo "== A3: corrected analysis =="
( cd partA && python3 corrected_analysis.py )

echo "== render written audit from results =="
( cd partA && python3 render_report.py )

echo "== B: capacity reconciliation =="
( cd partB && python3 capacity.py )   # skips cleanly if starter_kit/ is absent

echo "done"
