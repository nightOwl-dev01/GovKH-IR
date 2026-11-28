#!/usr/bin/env bash
# Rerun the backend pipeline on the current crawler manifest (no tables, no embed).
# Usage: setsid nohup ./rerun_pipeline.sh >> data/logs/pipeline.out 2>&1 < /dev/null &
set -euo pipefail
cd "$(dirname "$0")"
P=../.venv/bin/python
WORKERS="${WORKERS:-8}"
for step in load parse ocr parse enrich chunk index stats; do
  echo "== $(date -Is) start $step"
  if [ "$step" = ocr ]; then $P -m govkh ocr --workers "$WORKERS"; else $P -m govkh "$step"; fi
  echo "== $(date -Is) done $step"
done
echo "== $(date -Is) pipeline finished"
