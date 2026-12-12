#!/usr/bin/env bash
# Start the three services for the live demo: API without auto-reload (jobs stay in memory), render service, web.
# Logs go to out/demo-logs/. Stop everything with scripts/demo-stop.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p out/demo-logs

if curl -s -m 2 localhost:8000/docs >/dev/null 2>&1; then echo "Something already runs on :8000. Run scripts/demo-stop.sh first."; exit 1; fi

echo "Starting API (no reload) on :8000 …"
(cd services/api && nohup uv run fastapi run main.py --port 8000 > ../../out/demo-logs/api.log 2>&1 &)
echo "Starting render service on :3100 …"
nohup npm run start -w services/render > out/demo-logs/render.log 2>&1 &
echo "Starting web on :3000 …"
nohup npm run dev -w apps/web > out/demo-logs/web.log 2>&1 &

wait_for() {  # name, test command
  for _ in $(seq 1 120); do if eval "$2" >/dev/null 2>&1; then echo "  $1 ready"; return 0; fi; sleep 2; done
  echo "  $1 NOT ready after 4 min: see out/demo-logs/"; return 1
}
wait_for "API" "curl -sf -m 2 localhost:8000/library"
wait_for "render service" "curl -s -m 2 localhost:3100/health | grep -q '\"bundled\":true'"
wait_for "web" "curl -sf -m 30 localhost:3000/ -o /dev/null"
echo "All up. Next: scripts/demo-job.sh (makes the demo job and prints the 3 tab URLs)."
