# TikTok benchmark: design

Approved by Tibi, 12 Dec 2026 (after the intermediary demo). Built for the final demo.

## Intent

Today the planner and the judge follow `docs/editing-rules.md`, written by hand. The benchmark adds what is working on TikTok **right now** in the same genre and country: Apify scrapes the top TikToks, Gemini watches them, code turns the difference between the winners and the rest into a short **trend brief** with numbers. The planner plans with it, the judge scores against it, and the UI shows it ("Benchmarked against 48 TikToks in Romanian pop").

Pitch line: Refrencut doesn't just cut your video, it cuts it the way this week's winners in your genre are cut.

## Goals

- A checkbox on New job: **Benchmark against TikTok**, with a query field (sounds, @artists, #hashtags, plain search words). Ticking it starts the scan immediately, before Generate.
- The scan never blocks or breaks a job. Not finished in time, failed, no token: the job runs exactly as today, with one log line.
- The brief changes the planner (part, length, shot tags, hook), the judge (scores against the winning patterns, names them in the reason) and the TikTok caption hashtags.
- Visible: a "Benchmarking TikTok" step, log lines, and a "What's winning on TikTok" panel (rules + 3 top videos) on the job screen.
- Cached per query for 24 h. "Scan now" forces a fresh scan. The live demo reads the cache.

## Non-goals

- Training or fine-tuning any model. The brief goes into the prompts.
- Learning from the label's own posts (roadmap slide).
- Posting to TikTok, user accounts, scheduled scans, several scans in parallel.
- Re-hosting scraped videos. MP4s stay in `out/cache/benchmark/` for Gemini only.

## Anti-goals (failure even if it works)

- The demo depends on Apify being up at pitch time.
- The brief is generic advice ("use short hooks") instead of measured numbers from these videos.
- The benchmark overrides hard rules: cuts on beats, `shared/limits.json`, the user's clip length.

## Decisions

| Decision | Choice |
| --- | --- |
| Scraper | Apify actor `clockworks/tiktok-scraper`, called with `run-sync-get-dataset-items`, token `APIFY_TOKEN` in `.env` |
| Default target (demo) | Country **RO**, genre **Romanian pop**: query `#muzicaromaneasca #popromanesc #muzicanoua`. The user can edit it. |
| Size | 50 videos per scan, with MP4 and cover |
| Ranking | Engagement = (shares + saves) / views; videos under 1,000 views are dropped |
| Comparison | Top 20% vs bottom 20% by engagement (top half vs bottom half under 10 videos) |
| Brief | Written by code, not by Gemini: 3–8 rules, each with the winners' value and the others' value; the 8 most used hashtags among the winners (generic ones like #fyp removed); the 3 top videos |
| Watching | Gemini watches the MP4s 10 per request, 3 requests in parallel, prompt `prompts/tiktok_watch.md` |
| Waiting | The planner waits for a running scan at most 60 s after the analysis is done, then plans without it |
| Cache | `out/cache/benchmark/<sha1(query|country)[:16]>/`, fresh for 24 h |

## Parts

- `services/api/tiktok.py`: query parsing, Apify call, item normalisation, MP4 and cover download.
- `services/api/benchmark.py`: watching (Gemini), distilling (code), scan state, cache, background runner.
- `services/api/prompts/tiktok_watch.md`: what Gemini records per video.
- `main.py`: `POST /benchmark`, `GET /benchmark/{id}`, `GET /benchmark/{id}/files/{path}`; `POST /jobs` accepts `benchmark_id`.
- `pipeline.py`, `planner.py`, `judge.py`, `prompts/planner.md`, `prompts/judge.md`: use the brief.
- `models.py` + `apps/web/lib/api.ts`: benchmark types; `JobView.benchmark`; step `trends`.
- `apps/web/components/newjob/BenchmarkPanel.tsx`, `apps/web/components/job/TrendsPanel.tsx`.
- `scripts/demo-job.sh`: scans first, then makes the demo job with it.
- Docs: `services.md` (Apify row), `editing-rules.md` (how trends rank against the rules), `.env.example`.

## Left to the builder

Exact Apify field names (verified with one live call in task 1), the thresholds that decide which differences become rules, the panel's exact layout within the design system.
