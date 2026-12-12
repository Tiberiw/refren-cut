#!/usr/bin/env bash
# Make the demo job from library/ (first song, its lyrics, all footage), wait for it, warm up the pages and
# print the 3 tabs: 1) New job, 2) the AI reels (Results), 3) the editor on the best reel.
set -euo pipefail
cd "$(dirname "$0")/.."
song=$(ls library/songs | head -1)
lyrics="${song%.*}.txt"
args=(-F clip_length=30 --form-string "library_song=$song" --form-string "library_lyrics=$lyrics")
for f in library/footage/*.mp4; do args+=(--form-string "library_footage=$(basename "$f")"); done
job=$(curl -sf -m 120 "${args[@]}" localhost:8000/jobs | python3 -c 'import sys,json;print(json.load(sys.stdin)["job_id"])')
echo "Demo job $job started ($song, $(ls library/footage/*.mp4 | wc -l) footage files). Waiting …"
while true; do
  st=$(curl -s -m 5 localhost:8000/jobs/$job | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(d.get("status"), " ".join("%s:%s:%s" % (c["clip_id"], c["status"], c.get("score")) for c in d.get("clips", [])))' || echo "?")
  echo "  $(date +%H:%M:%S) $st"
  case "$st" in done*|failed*) break;; esac
  sleep 15
done
best=$(curl -s localhost:8000/jobs/$job | python3 -c '
import sys,json
d=json.load(sys.stdin)
cl=[c for c in d["clips"] if c["status"]=="ready"]
cl.sort(key=lambda c: -(c.get("score") or 0))
print(cl[0]["clip_id"] if cl else "c1")')
for u in "/" "/jobs/$job" "/jobs/$job/edit/$best"; do curl -s -m 120 -o /dev/null "localhost:3000$u"; done  # compile once
echo "$job" > out/demo-job.txt
cat <<EOT

Open these 3 tabs (in this order):
  1. New job (live run during the pitch):  http://localhost:3000/
  2. The AI reels (Results):               http://localhost:3000/jobs/$job
  3. The editor on the best reel ($best):  http://localhost:3000/jobs/$job/edit/$best
EOT
