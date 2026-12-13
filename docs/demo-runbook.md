# Demo runbook (this laptop)

The live demo runs on this laptop. Three browser tabs show three phases of the app. Pitch flow: `docs/hackathon.md` → "Demo script".

## Before the demo (once, about 10 minutes)

1. Stop anything still running, then start the demo services:
   ```bash
   scripts/demo-stop.sh
   scripts/demo-start.sh
   ```
   - The API runs **without auto-reload** (`fastapi run`), so editing a file won't restart it and wipe the jobs. Finished jobs are also saved to `out/<job>/job.pkl` and come back after a restart.
   - Logs: `out/demo-logs/`.
2. Make the demo job (it runs the TikTok benchmark first; `APIFY_TOKEN` or `APIFY_API_KEY` must be in `.env`):
   ```bash
   scripts/demo-job.sh
   ```
   It takes about 5 minutes with the cache warm. It prints the three tab URLs and saves the job id in `out/demo-job.txt`.
   Then the visualizer demo (song and lyrics, no footage: the 16:9 generated visualizer, about 5 minutes):
   ```bash
   scripts/demo-visualizer-job.sh            # or: scripts/demo-visualizer-job.sh <finished job id>
   ```
   It saves the job id in `out/demo-visualizer-job.txt`; the **Visualizer demo** button on New job opens it.
3. Open the 3 tabs in Chrome, in this order:
   1. **New job:** `http://localhost:3000/`. **Load demo** opens the finished demo job (the AI reels, from `out/demo-job.txt`). Without a demo job it fills the form from `library/` instead.
   2. **The AI reels (Results)** of the demo job: play the top card once to check it has sound.
   3. **The editor** on the best reel: press Play once (the Player loads its footage) and scrub once.
4. Set the browser zoom so each tab fits the projector (Ctrl + / Ctrl −). Turn off notifications. Unmute.

## During the demo

- **TikTok benchmark:** on New job, tick **Benchmark against TikTok** before Generate. The default search is Romanian pop (`#muzicaromaneasca #popromanesc #muzicanoua`, RO) and is already cached by `demo-job.sh`, so it shows "Benchmarked against N TikToks" at once. The Results tab shows "What's winning on TikTok".

- **0:00:** Tab 1, press **Generate**. A live job runs in the background while you talk (about 3–5 minutes with the cache warm).
  - Only one job runs at a time, so the demo job must be finished before this.
- **Results:** switch to Tab 2 (the finished demo job) and play #1 full screen with sound, then #2. Read its reason aloud.
- **Editor:** switch to Tab 3. Show:
  - swap a shot, change the caption colour, change the look;
  - Export (saves and re-renders).
- **If there's time:** go back to Tab 1, which is now showing the live job's progress or results.

## If something goes wrong

| Problem | Fix |
| --- | --- |
| A tab says "Job not found" | Reload the tab. The job comes back from `out/<job>/job.pkl`. If it doesn't, run `scripts/demo-job.sh` again (5 min). |
| A reel card says "failed" | Usually a network blip on the hotspot. Open it in the editor and press Export to re-render (about 40 s). |
| Nothing loads | `scripts/demo-stop.sh && scripts/demo-start.sh`, then reload the tabs. |
| The live job is slow or Gemini errors | Keep talking and show Tabs 2 and 3. The pipeline falls back on its own and never breaks. |
| Total failure | Play the backup screen recording. |

## Not on this laptop / to do before the demo

- Backup screen recording of the full flow (Tabs 1 → 2 → 3).
- Phone hotspot tested with this laptop. WSL resets the hotspot interface every minute or so; renders retry on their own.
- `.env` has the **paid** Gemini key.
