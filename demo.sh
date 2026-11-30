#!/usr/bin/env bash
# Public demo from this laptop: database + API + built frontend, shared through a Cloudflare quick tunnel.
#   ./demo.sh            # prints a https://<random>.trycloudflare.com link; Ctrl+C stops everything
# The link changes on every run and works only while this script runs. No Cloudflare account is needed.
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$PWD
LOG=$ROOT/backend/data/logs/demo
mkdir -p "$LOG"
pids=()
cleanup() { echo; echo "Stopping demo..."; kill "${pids[@]}" 2>/dev/null || true; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM

# 1. database (left running afterwards, like in normal development)
pg_isready -q -h 127.0.0.1 -p 5433 || pg_ctl -D .local/pg -l .local/pg.log -w start

# 2. API on localhost only; the embedder on the CPU so the reranker fits on the 4 GB GPU
(cd backend && GOVKH_EMBED_DEVICE=cpu exec ../.venv/bin/uvicorn govkh.api:app --host 127.0.0.1 --port 8000) \
  > "$LOG/api.log" 2>&1 &
pids+=($!)
echo -n "Starting the API (loads indexes and models, up to a few minutes)"
until curl -sf http://127.0.0.1:8000/api/health > /dev/null; do
  kill -0 "${pids[0]}" 2>/dev/null || { echo; echo "API failed, see $LOG/api.log"; tail -20 "$LOG/api.log"; exit 1; }
  echo -n .; sleep 2
done
echo " ok"

# 3. production build of the frontend, served by vite preview (proxies /api to the API)
(cd frontend && npm run build --silent > "$LOG/build.log" 2>&1) || { echo "frontend build failed, see $LOG/build.log"; exit 1; }
(cd frontend && exec npx vite preview --host 127.0.0.1 --port 4173 --strictPort) > "$LOG/web.log" 2>&1 &
pids+=($!)
until curl -sf http://127.0.0.1:4173 > /dev/null; do sleep 1; done
echo "Local:  http://127.0.0.1:4173"

# 4. public tunnel
cloudflared tunnel --no-autoupdate --url http://127.0.0.1:4173 > "$LOG/tunnel.log" 2>&1 &
pids+=($!)
url=""
for _ in $(seq 60); do
  url=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$LOG/tunnel.log" | head -1 || true)
  [ -n "$url" ] && break; sleep 1
done
[ -n "$url" ] || { echo "tunnel did not start, see $LOG/tunnel.log"; exit 1; }
echo "Public: $url"
echo "Logs in $LOG. Press Ctrl+C to stop."
wait -n "${pids[@]}"
echo "A demo process exited; check $LOG."
