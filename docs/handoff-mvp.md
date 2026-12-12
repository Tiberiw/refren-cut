# Handoff: what's left for the MVP (12 Dec, ~16:00)

Read `CLAUDE.md` first (rules: stage files by name, never commit `.env`, push after each task, code freeze 21:00).

## Where we are

The whole flow works end to end on real material: song + lyrics + 53 footage files in, 4 ranked clips out.
The last real job is `29bbc176` (Si scuze):

| Clip | Part | Length | Judge | Judge's main complaint |
| --- | --- | --- | --- | --- |
| c1 | chorus 0:50, hype | 30 s | 7.4 | dark concert footage mixed with casual vlog clips |
| c4 (AI's pick) | verse 0:25 | 25 s | 7.3 | one audience angle for too long |
| c2 | pre-chorus + chorus 1:00 | 30 s | 6.8 | phone clips cut against concert footage |
| c3 | bridge 1:16, calm | 30 s | 6.8 | one distant concert shot for the first ~18 s |

What is proven on that job:
- allin1: 150 BPM, 338 beats, 4 choruses found (0:50, 1:03, 1:42, 1:54).
- ElevenLabs: all 230 sung words timed, with correct ă â î ș ț.
- Gemini: footage tags, crop centre and scores for all 53 files; the planner picked 4 different parts and 3 styles; the judge scored all 4.
- Remotion render: 1080×1920, 30 fps, with sound. Karaoke captions work.

Look at it: `http://localhost:3000/jobs/29bbc176` (Results) and `http://localhost:3000/jobs/29bbc176/edit/c1` (Editor).

## Speed (measured on Tibi's laptop)

| Step | First time for new footage | Again (cached) |
| --- | --- | --- |
| Proxies (1080p) | ~20 min for 53 files, now in the background while the AI works | seconds |
| Song structure + lyric timing | 1–2 min | seconds |
| Gemini footage | 10 small copies per request; ~2–3 min | seconds |
| Planner | ~20 s | ~20 s |
| Render | **~2.5 min per 30 s clip**, one after another | same |
| Judge | ~20 s per clip, runs while the next clip renders | same |

All analysis is cached in `out/cache/` by file content (proxies, song, vocals, words, Gemini shots).

**Render findings (5 s test renders of c1):**
- About 2/3 of the render time is Remotion pulling frames out of the footage (`OffthreadVideo`). A test with no video: 7.9 s; with video: 21–25 s.
- These made no real difference:
  - GPU flags (`gl: angle`, `vulkan`)
  - 4/8/16 workers
  - `offthreadVideoThreads: 8`
  - a bigger frame cache
  - x264 `veryfast`
- No colour grade saves 12%; 720p output saves 20%.
- `@remotion/media` `<Video>` was **slower** (42 s). Don't use it.
- So a stronger GPU alone probably won't help much; a faster CPU will.
- Untested ideas, in this order:
  1. **Render 2 clips at once**, each with half the cores. The frame pulling seems to run one frame at a time per render, so two renders may nearly double throughput. Change `services/render/src/server.ts` (queue) and `pipeline.py` (render loop).
  2. 720p proxies: fewer pixels to pull per frame. Bump `PROXY_VERSION` so the cache rebuilds.
  3. 720p quick render for the Results card, 1080p only on Export.

## What's left, in priority order

1. **Editor on a real clip (Lane C).** The real Remotion Player is in the editor (`apps/web/components/editor/PlayerPreview.tsx`, `lib/playerSync.ts`) but has never been checked by hand.
   - Open `/jobs/29bbc176/edit/c1`.
   - Check: play, pause, scrub and click on the timeline (playhead stays in sync), captions, the colour look.
   - Fix what breaks.
2. **Editor server actions on a real clip.** Each must change the preview right away:
   - Save (new `project.vN.json`, re-render, card shows "updating")
   - Move moment
   - Length
   - Style
   - Reset to AI version
   - Make another version
   - Endpoints are in `services/api/main.py`; logic is in `edits.py`.
3. **Quality pass on footage choice (Task 22).** This is what the judge complains about. In `services/api/project.py`:
   - Don't put pieces of the same file back to back. c3 looks like one 18 s shot.
   - Avoid shots tagged `dark` / `blurry` when better ones exist.
   - Honour the plan's `prefer_tags` more strongly.
   - Keep a clip visually consistent: don't alternate concert and vlog every cut.
   - Check the crop: many shots have `subject_x` 0.5.
   - Check the 4 packs/looks look clearly different.
   - The debug files are in `out/<job>/debug/` (every prompt and answer).
4. **Render speed:** try idea 1 above. Measure first; keep it only if it's faster.
5. **From 19:00:**
   - Golden run on the demo song, timed, with cost.
   - Screen-record a backup video.
   - Test the phone hotspot.
   - Deck.
   - Rehearse twice.
   - Code freeze at 21:00.

Open questions for Tibi:
- Possible lyric typos in `library/lyrics/si-scuze.txt`: "Mă faci uit", "toate-njur".
- The TS/Python parity test for edit functions is still deferred.

## Setting up a second laptop

1. `git pull --rebase`, then `npm install` (root) and `cd services/api && uv sync`.
2. ffmpeg on PATH (`winget install --id Gyan.FFmpeg -e`).
3. `.env` at the repo root. Get the keys from Tibi privately, never through git:
   - `GEMINI_API_KEY`: must be the **paid** one. The free tier allows 20 requests per day and can't finish a job.
   - `REPLICATE_API_TOKEN`
   - `ELEVENLABS_API_KEY`
4. `library/` is gitignored. Copy it from Tibi: `songs/si-scuze.wav`, `lyrics/si-scuze.txt`, `footage/` (53 muted mp4s).
5. Cache: copy `refrencut-cache.zip`, then `cd services/api && uv run python cache_tool.py unpack <path>/refrencut-cache.zip`. It saves ~20 min of proxies plus all the Gemini, allin1 and ElevenLabs calls for this song and footage.
6. Start everything:
   - API: `cd services/api && uv run fastapi dev main.py`
   - Render service: `npm run start -w services/render` (downloads Chrome Headless Shell on first start)
   - Web: `npm run dev -w apps/web`
7. Start a job from the New job screen using the library files. Or with curl, sending `library_song`, `library_lyrics`, `library_footage` (one per file) and `clip_length`. Send lyrics with `library_lyrics=si-scuze.txt`, not pasted through a Windows shell: that breaks ș/ț.

## Gotchas

- `fastapi dev` reloads on any change in `services/api`, and jobs live in memory. Don't edit API files while a job runs; use a git worktree.
- Gemini over venue Wi-Fi: "server disconnected" and SSL EOF happen. The pipeline retries once, then falls back (motion scan / default plans / no score) and never caches a fallback, so the next run asks again.
- Tests:
  - Python: `cd services/api && uv run pytest -q` (213 pass)
  - TS: `npx vitest run` at the root
  - Typecheck: `npx tsc --noEmit -p apps/web`
