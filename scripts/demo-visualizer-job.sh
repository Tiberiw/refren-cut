#!/usr/bin/env bash
# Make the visualizer demo job from library/ (first song and its lyrics, no footage: the 16:9 generated visualizer)
# with the TikTok benchmark,
# wait for it, warm up its page and save its id in out/demo-visualizer-job.txt for the "Visualizer demo" button.
# Pass an existing finished job id to use that one instead of making a new job.
set -euo pipefail
cd "$(dirname "$0")/.."
job="${1:-}"
if [ -z "$job" ]; then
  song=$(ls library/songs | head -1)
  lyrics="${song%.*}.txt"
  args=(-F clip_length=30 --form-string "library_song=$song" --form-string "library_lyrics=$lyrics")
  # the same TikTok benchmark as demo-job.sh (cached for 24 h), so Results shows "What's winning on TikTok"
  bench=$(curl -sf -m 30 -H 'Content-Type: application/json' -d '{"query":"#muzicaromaneasca #popromanesc #muzicanoua","country":"RO"}' \
    localhost:8000/benchmark | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])' || true)
  if [ -n "$bench" ]; then
    for _ in $(seq 1 60); do
      bst=$(curl -s -m 5 localhost:8000/benchmark/$bench | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["status"], d["message"])' || echo "?")
      echo "  TikTok benchmark: $bst"
      case "$bst" in done*|failed*) break;; esac
      sleep 10
    done
    args+=(--form-string "benchmark_id=$bench")
  fi
  job=$(curl -sf -m 120 "${args[@]}" localhost:8000/jobs | python3 -c 'import sys,json;print(json.load(sys.stdin)["job_id"])')
  echo "Visualizer demo job $job started ($song, no footage). Waiting …"
fi
while true; do
  st=$(curl -s -m 5 localhost:8000/jobs/$job | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(d.get("status"), " ".join("%s:%s:%s" % (c["clip_id"], c["status"], c.get("score")) for c in d.get("clips", [])))' || echo "?")
  echo "  $(date +%H:%M:%S) $st"
  case "$st" in done*|failed*) break;; esac
  sleep 15
done
curl -s -m 120 -o /dev/null "localhost:3000/jobs/$job"  # compile once
echo "$job" > out/demo-visualizer-job.txt
echo
echo "Visualizer demo (the Visualizer demo button opens it):  http://localhost:3000/jobs/$job"
