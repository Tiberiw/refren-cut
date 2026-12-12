# TikTok benchmark Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A pre-Generate "Benchmark against TikTok" step: Apify scrapes top TikToks in the genre and country, Gemini watches them, code distils a trend brief that the planner, judge and UI use.

**Architecture:** `tiktok.py` fetches and downloads; `benchmark.py` watches (Gemini, batched), distils (pure code), caches and runs scans in the background. `main.py` exposes scan endpoints; jobs take an optional `benchmark_id`; the pipeline waits briefly for the brief before planning and passes it as `$trends` into the planner and judge prompts. The UI adds a panel on New job and a trends panel on the job screen.

**Tech Stack:** Python 3.12, FastAPI, httpx, pydantic, pytest; Next.js + vitest.

**Spec:** `docs/superpowers/specs/2026-12-12-tiktok-benchmark-design.md`

## Global Constraints

- Never commit `.env`; `APIFY_TOKEN` lives only there. Stage files by name.
- Prompts live in `services/api/prompts/*.md`, loaded with `load_prompt`.
- The benchmark can't break a job: every failure becomes a log line and the job runs as without it.
- The brief never overrides beats, `shared/limits.json` or the user's clip length.
- Default query `#muzicaromaneasca #popromanesc #muzicanoua`, country `RO`, 50 videos, 24 h cache, 60 s planner grace.
- Engagement = (shares + saves) / views; drop videos under 1,000 views.
- UI uses design-system tokens only; Generate stays the one gradient button.
- Commits end with the session's Co-Authored-By / Claude-Session lines.

## Review Focus

- Apify returns 0 items, or items without MP4 URLs: the scan ends `done` with a metadata-only brief or `failed` with a readable message, never an exception in the job.
- `APIFY_TOKEN` missing: `POST /benchmark` still answers; the scan fails with "APIFY_TOKEN is missing in .env".
- Gemini answers fewer videos than sent, or bad indexes: unmatched videos are skipped, the brief uses the rest.
- Two scans for the same query at once: the second call returns the running scan's id.
- Romanian letters in the query (ă î ș ț) survive into the Apify input and the cache key.

---

### Task 1: Apify client (`tiktok.py`)

**Files:** Create `services/api/tiktok.py`, `services/api/tests/test_tiktok.py`. Modify `services/api/config.py` (`APIFY_TOKEN`, `APIFY_ACTOR = "clockworks~tiktok-scraper"`), `.env.example`.

**Interfaces — Produces:**
- `models.TikTokVideo(id, url, author, caption, hashtags: list[str], views, likes, shares, comments, saves: int, duration: float, sound: str, posted: str, video_src: str | None, cover_src: str | None, mp4: str | None = None, cover: str | None = None)`
- `parse_query(q: str) -> dict` → `{"hashtags": [...no #], "profiles": [...no @], "musicURLs": [...], "searchQueries": [rest joined, or empty]}`
- `apify_input(q: str, n: int) -> dict` (actor input: parsed lists, `resultsPerPage`, `shouldDownloadVideos: True`, `shouldDownloadCovers: True`, `proxyCountryCode: "RO"`)
- `fetch(q: str, n: int, *, client: httpx.Client | None = None) -> list[TikTokVideo]` — POST `/v2/acts/{actor}/run-sync-get-dataset-items`, `Authorization: Bearer`, timeout 300 s; raises `TikTokError` with a readable message (missing token, HTTP error).
- `normalise(item: dict) -> TikTokVideo | None` (None when the item has no id or no views)
- `download(v: TikTokVideo, folder: Path, *, client=None) -> TikTokVideo` (sets `mp4`/`cover` relative names; a failed download leaves them None)

- [ ] Tests: `parse_query("#muzicaromaneasca @artist https://www.tiktok.com/music/x-123 muzică nouă")` splits correctly and keeps `ă`; `fetch` with an `httpx.MockTransport` sends the bearer token and the parsed input, returns normalised videos, drops items without views; missing token raises `TikTokError("APIFY_TOKEN is missing in .env")`; HTTP 402 raises `TikTokError` mentioning 402; `download` writes the files, and a 403 leaves `mp4=None`.
- [ ] Run them red, implement, run green.
- [ ] One live call (`uv run python -c ...` with n=3) to confirm field names; save the raw answer to `out/cache/benchmark/live-sample.json` (gitignored), adjust `normalise`.
- [ ] Commit.

### Task 2: Watching + distilling (`benchmark.py` part 1)

**Files:** Create `services/api/benchmark.py`, `services/api/prompts/tiktok_watch.md`, `services/api/tests/test_benchmark.py`. Modify `services/api/models.py`.

**Interfaces — Produces:**
- `models.VideoEdit(index: int, hook_s: float, part: Literal["chorus","hook","verse","drop","intro","other"], cuts: int, caption_words: float, karaoke: bool, text_hook: bool, face_first_2s: bool, format: Literal["performance","camera_roll","dance","lipsync","story","other"], shot_tags: list[str] = [])`
- `models.TrendRule(text: str, winners: str, others: str)`, `models.TopVideo(url, author, cover_url: str, views: int, engagement: float)`
- `models.TrendBrief(query, country, scanned_at: str, n_videos: int, n_watched: int, rules: list[TrendRule], hashtags: list[str], top: list[TopVideo])`
- `watch(llm, videos: list[TikTokVideo], folder: Path, debug: Path) -> dict[str, VideoEdit]` (by video id; 10 per request, 3 parallel; a failed batch is skipped)
- `engagement(v) -> float`; `distil(query, country, videos, edits, cover_url: Callable[[TikTokVideo], str]) -> TrendBrief`
- `brief_text(b: TrendBrief | None) -> str` (prompt block; "No TikTok benchmark for this job." when None)

- [ ] Tests: `watch` sends 10 files per request and maps answers by index; a batch error skips only that batch; `distil` on synthetic videos where winners open on the chorus and cut faster produces rules naming chorus share and cuts/sec with both values; hashtags drop `fyp/foryou/foryoupage/viral`; under 1,000 views excluded; under 10 videos compares halves; no edits → rules from duration only, still a brief; `brief_text(None)` fallback.
- [ ] Red, implement, green, commit.

### Task 3: Scans, cache, endpoints

**Files:** Modify `services/api/benchmark.py`, `services/api/main.py`, `services/api/models.py`; test `services/api/tests/test_benchmark.py`, `test_api.py`.

**Interfaces — Produces:**
- `models.BenchmarkView(id, status: Literal["scanning","watching","done","failed"], message: str, query: str, country: str, brief: TrendBrief | None)`
- `benchmark.key(query, country) -> str` (sha1 of normalised query|country, 16 chars)
- `benchmark.start(query: str, country="RO", force=False, services: ScanServices | None = None) -> BenchmarkView` (fresh cache < 24 h → done at once; running scan with the same key → that one)
- `benchmark.get(id) -> BenchmarkView | None` (memory, else `brief.json` from disk)
- `benchmark.wait(id, timeout: float) -> TrendBrief | None`
- `ScanServices(fetch, download, llm)` dataclass, `real_scan_services()`
- Endpoints: `POST /benchmark` (`{query, country?, force?}`) → BenchmarkView; `GET /benchmark/{id}`; `GET /benchmark/{id}/files/{path}`.

- [ ] Tests: start → done with a brief using fakes; fresh cache skips fetch; force refetches; same key while running returns the same id; fetch error → `failed` with message; `wait` returns None on timeout; API endpoints round-trip; files endpoint refuses `..`.
- [ ] Red, implement, green, commit.

### Task 4: Pipeline, planner, judge

**Files:** Modify `services/api/jobs.py` (`Job.benchmark_id`, step `("trends", "Benchmarking TikTok")` first), `models.py` (`StepKey` + `"trends"`, `JobView.benchmark: BenchmarkView | None`), `main.py` (`benchmark_id` form field), `pipeline.py`, `planner.py` (`trends: str = ""`, `hashtags` used in `_caption`), `judge.py` (`trends: str = ""`), `prompts/planner.md`, `prompts/judge.md`, `docs/editing-rules.md` (a "Trends" section). Tests in `test_pipeline.py`, `test_planner.py`, `test_judge.py`, `test_api.py`.

- [ ] Tests: no benchmark → trends step `skipped`, prompts contain "No TikTok benchmark"; with a done brief → step done, planner and judge prompts contain a rule text, log "Benchmarked against N TikToks"; still scanning past grace → log "TikTok benchmark not ready; planning without it", job still makes 4 clips; default plans use the brief's hashtags.
- [ ] Red, implement, green, full `uv run pytest -q`, commit.

### Task 5: Frontend

**Files:** Modify `apps/web/lib/api.ts` (types, `startBenchmark`, `getBenchmark`, `benchmarkId` in `createJob`), `components/newjob/NewJobForm.tsx`; create `components/newjob/BenchmarkPanel.tsx`, `components/job/TrendsPanel.tsx`; modify `components/job/JobScreen.tsx`; tests in `newjob.test.tsx`, `job.test.tsx`.

- [ ] Tests: ticking the box calls `startBenchmark` with the default query and shows the status; Generate sends `benchmark_id` when ticked and done or running, none when unticked; TrendsPanel renders rules and top videos when `job.benchmark.brief` exists, nothing otherwise.
- [ ] Red, implement, green (`npx vitest run`), commit.

### Task 6: Demo wiring, docs, live run

**Files:** `scripts/demo-job.sh`, `docs/services.md`, `docs/demo-runbook.md`.

- [ ] `demo-job.sh` starts the scan with the default query, waits until done/failed (max 10 min), passes `benchmark_id`.
- [ ] Docs: Apify row + gotchas; runbook step.
- [ ] Live: start services, run a scan, check the brief reads sensibly, run a job with it in the UI.
- [ ] Commit, push.
