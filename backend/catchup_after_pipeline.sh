#!/usr/bin/env bash
# Wait for rerun_pipeline.sh to exit, then pick up manifest changes made after it loaded.
# Every step is incremental, so this only processes new or changed documents.
# Usage: setsid nohup ./catchup_after_pipeline.sh >> data/logs/catchup.out 2>&1 < /dev/null &
set -euo pipefail
cd "$(dirname "$0")"
P=../.venv/bin/python
WAIT_PID="${WAIT_PID:-}"
if [ -n "$WAIT_PID" ]; then
  echo "== $(date -Is) waiting for pid $WAIT_PID"
  while kill -0 "$WAIT_PID" 2>/dev/null; do sleep 30; done
fi
for step in load parse ocr parse enrich chunk index; do
  echo "== $(date -Is) start $step"
  if [ "$step" = ocr ]; then $P -m govkh ocr --workers "${WORKERS:-12}"; else $P -m govkh "$step"; fi
  echo "== $(date -Is) done $step"
done
echo "== $(date -Is) catch-up finished"
