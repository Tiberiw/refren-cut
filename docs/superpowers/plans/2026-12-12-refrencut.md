# Refrencut Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn a song, its lyrics and raw footage into 4 ranked, beat-cut, captioned 9:16 clips, each with its own effect pack and look, plus a CapCut-style editor with instant preview.

**Architecture:** FastAPI runs the pipeline (proxies → analysis → Gemini planner → build `project.json` → render → Gemini judge). One Remotion composition (`packages/composition`) draws a `project.json`: the web editor shows it live in the Remotion Player, and a Node render service renders the same composition to MP4. Pure edit functions in TypeScript give instant edits in the browser; Python re-validates on save with the same limits from `shared/limits.json`.

**Tech Stack:** Python 3.12 + FastAPI + uv + pytest + httpx + pydantic v2 + google-genai + replicate + librosa · Node 22 + Remotion 4 (`remotion`, `@remotion/player`, `@remotion/bundler`, `@remotion/renderer`) + express + vitest · Next.js (app router) + Tailwind + shadcn/ui + zustand · ffmpeg 7.

**Spec:** `docs/superpowers/specs/2026-12-12-refrencut-design.md` (design system: `docs/web_video_editor_ui_color_system.md`). Read both before any task.

## Global Constraints

- No code written before 10:00 on 12 Dec. Code freeze 21:00. `main` works from 13:00 on; small commits.
- Never commit `.env`. Every LLM call uses Gemini, model from `GEMINI_MODEL` (`gemini-3.8-flash`). No Claude/Anthropic API anywhere.
- Romanian text uses ș ț (U+0219, U+021B, U+0218, U+021A); normalise ş ţ Ş Ţ on input. Lyrics are used as given, never transcribed or translated.
- Clip starts and cuts land on real beats. `clip_t = song_t - song_start`.
- The LLM can't break a job: bad JSON → retry once with the error → code fallback. Every prompt and raw response saved to `out/<job_id>/debug/`.
- Prompts live in `services/api/prompts/*.md`, loaded at runtime with `string.Template` (`$var`), never inlined in Python.
- Render only from `project.json`. All edit limits come from `shared/limits.json`, read by both Python and TypeScript.
- 4 clips per job. Clips 1–3: user length, 20–40 s. Clip 4 ("AI's pick"): planner's length, 20–50 s. At most 3 clips share the same song part.
- Within one clip a shot is never used twice; across clips reuse is allowed.
- Export 1080×1920, 30 fps, H.264. One job at a time.
- UI copy in English; reasons in English; captions in the language sung.
- UI colours only from the design-system tokens; one accent colour per button/pill/badge; one `grad-export` CTA per screen.

## Review Focus

1. **Lyrics with cedilla letters, blank lines, repeated choruses, mixed RO/EN** → captions show ș/ț, repeated lines are timed separately, English lines unchanged. Test in Task 8.
2. **allin1 fails or finds no chorus** → librosa beats + chorus from the most repeated lyric block; job still makes 4 clips. Tests in Tasks 7 and 16.
3. **Too little footage** (one 20 s file for 4 × 40 s clips) → shots split and slowed (never below 0.5×), never reused inside a clip, no crash. Test in Task 10.
4. **Gemini returns junk** (bad JSON, starts not among candidates, 4 plans on the same part, clip 4 at 70 s) → retry, snap to candidates, rebalance parts, clamp lengths. Test in Task 5.
5. **Clip runs past the song end** (late chorus + 40 s) → start moves earlier to a downbeat so the clip fits; length never below 20 s. Test in Task 10.

---

## File structure

```text
package.json                     npm workspaces: apps/web, packages/composition, services/render
shared/limits.json               every numeric limit (Python + TS read it)
library/                         test materials (gitignored)
services/api/                    uv project
  config.py                      env, paths (DATA, OUT, FONTS, LIBRARY), limits loader
  models.py                      pydantic: Project + parts, analysis types, plans, job views
  jobs.py                        in-memory job store, log(), step states, one-job lock
  main.py                        FastAPI routes + static files
  lyrics.py                      normalise, split lines, repeated-block chorus
  llm.py                         Llm protocol, GeminiLlm (json + retry + debug save), prompt loader
  analysis/media.py              ffprobe, proxies, thumbnails, motion scan
  analysis/song.py               allin1 via Replicate, librosa fallback, waveform peaks
  analysis/voice.py              ElevenLabs isolation + forced alignment, vocal peaks
  analysis/footage.py            Gemini shots, split long shots, motion-only fallback
  analysis/markers.py            kicks/snares/sections → candidates (moments)
  planner.py                     planner prompt, validation, rebalance, default plan
  packs.py                       4 effect packs + 4 looks
  captions.py                    word timings → caption lines
  project.py                     build_project(), validate_project()
  edits.py                       server actions: move_moment, set_length, set_style, reset, variant
  render.py                      client for the render service
  judge.py                       Gemini judge + sort
  pipeline.py                    runs one job
  prompts/{footage,planner,judge}.md
  tests/…
packages/composition/src/
  types.ts                       Project type (mirror of models.Project)
  limits.ts                      imports shared/limits.json
  edits.ts                       pure edit functions + normalize()
  timing.ts                      keyframe/effect math (pure)
  Clip.tsx, ShotLayer.tsx, Captions.tsx, Grade.tsx, fonts.ts, Root.tsx, index.ts
services/render/src/server.ts    POST /render
apps/web/
  app/globals.css                design-system tokens
  components/ds/*                CtaButton, Pill, Toggle, Slider, DropZone, Header, ColorField
  app/page.tsx                   New job
  app/jobs/[id]/page.tsx         Generating → Results
  app/jobs/[id]/edit/[clip]/page.tsx   Editor
  lib/api.ts, lib/editor-store.ts
```

## Shared contracts (defined in Task 3, used everywhere)

`project.json` (snake_case on both sides; all times in seconds; shot/effect/caption times are clip time):

```ts
type Part = "prechorus_chorus" | "chorus" | "hook" | "verse" | "bridge";
type Style = "calm" | "normal" | "hype";
type PackId = "punch" | "flash" | "cinematic" | "minimal";
type LookId = "warm" | "cold" | "punchy" | "film";
type EffectType = "punch_in" | "flash" | "whip" | "shake" | "build_zoom";
type Transition = "none" | "flash" | "whip" | "zoom";
interface Project {
  version: number; job_id: string; clip_id: string;
  song_start: number; length: number; fps: 30; width: 1080; height: 1920;
  part: Part; style: Style; pack: PackId; look: LookId; seed: number;
  caption_style: { font: string; highlight: string; text: string; outline: string };
  adjustment: { exposure: number; contrast: number; saturation: number; temperature: number; vignette: number; grain: number };
  shots: { id: string; shot_ref: string; clip_t: number; length: number; footage: string; footage_start: number;
           footage_duration: number; speed: number; frame_blend: boolean; crop_x: number; crop_y: number;
           punch: number; transition_in: Transition }[];
  effects: { id: string; t: number; type: EffectType; duration: number; intensity: number }[];
  effects_enabled: Record<EffectType, boolean>;
  captions: { id: string; words: { w: string; start: number; end: number }[]; y: number }[];
  audio: { src: string; fade_in: number; fade_out: number };
  markers: { beats: number[]; downbeats: number[]; kicks: number[]; snares: number[]; vocal_peaks: number[];
             sections: { start: number; end: number; label: string }[] };
  meta: { reason: string; tiktok_caption: string; score: number | null; ai_pick: boolean;
          variant_of: string | null; edited_by: "ai" | "human" };
}
```

`footage` and `audio.src` are paths relative to `out/<job_id>/` (e.g. `proxies/concert.mp4`, `song.wav`). The composition receives `assetBase` (e.g. `http://localhost:8000/files/<job_id>`) and `fontBase` (`http://localhost:8000/fonts`) as input props.

`shared/limits.json`:

```json
{
  "user_length": [20, 40], "ai_length": [20, 50], "max_same_part": 3, "clips_per_job": 4,
  "min_cut": 0.35, "max_shot_bars": 2, "speed": [0.5, 2.0], "punch": [0, 0.15],
  "effect_duration": { "punch_in": [0.2, 0.4], "flash": [0.1, 0.1], "whip": [0.2, 0.4],
                       "shake": [0.15, 0.25], "build_zoom": [2.0, 4.0] },
  "build_zoom_max_scale": 1.15, "shake_max_rotation_deg": 2, "intensity": [0, 1],
  "adjustment": { "exposure": [-1, 1], "contrast": [-1, 1], "saturation": [-1, 1],
                  "temperature": [-1, 1], "vignette": [0, 1], "grain": [0, 1] },
  "fade_in": [0, 1.0], "fade_out": [0, 1.5], "caption_words_per_line": [2, 4], "caption_y": 0.72
}
```

Job view (`GET /jobs/{id}`):

```ts
interface JobView {
  id: string; status: "analysing" | "planning" | "rendering" | "judging" | "done" | "failed"; error: string | null;
  steps: { key: "song" | "lyrics" | "footage" | "plan" | "render" | "judge"; label: string;
           state: "pending" | "active" | "done" | "skipped" }[];
  log: { t: number; msg: string }[];
  song: { duration: number; peaks: number[]; beats: number[]; sections: { start: number; end: number; label: string }[] } | null;
  shots: { id: string; thumb_url: string; score: number; tags: string[]; footage: string; start: number; end: number }[];
  moments: { start: number; part: Part; lyric: string }[];
  clips: { clip_id: string; status: "planned" | "rendering" | "ready" | "updating" | "failed"; video_url: string | null;
           part: Part; length: number; ai_pick: boolean; score: number | null; reason: string;
           tiktok_caption: string; variant_of: string | null }[];
  sorted: boolean; caption_style: Project["caption_style"];
  looks: Record<LookId, Project["adjustment"]>;
}
```

## Owners and schedule

| Phase | Time | Tibi (API + planner) | Media engineer | Frontend |
| --- | --- | --- | --- | --- |
| 0 | 10:00–10:45 | Task 1, Task 3 | Task 2 (gate) | Task 13 |
| 1 | 10:45–13:00 | Tasks 4, 5, 8, 9 | Tasks 6, 7, 10, 11, 12 | Tasks 14, 15 |
| E2E | 13:00 | Task 16 | Task 16 | Task 16 |
| 2 | 13:00–19:00 | Tasks 17, 18 | Task 22 (polish), Task 12 hardening | Tasks 19–21 |
| 3 | 19:00–21:00 | Task 25 | Task 25 | Task 23 (nice), Task 25 |

Task 24 (Gemini effects pass) only if everything else is solid.

## Parallel sessions (lanes)

The work runs in 3 Claude Code sessions, one per lane. Each lane **owns its files**; a session never edits another lane's files. If it needs a change there, it asks that lane. This replaces the owner table above where they differ.

| Lane | Tasks | Owns (only this lane edits) |
| --- | --- | --- |
| **A. API and brains** (Tibi) | 1, 3, 4, 5, 8, 9, 16, 17, 18, 24, 25 | `shared/`, `services/api/{config,models,jobs,main,llm,planner,judge,edits,pipeline,lyrics}.py`, `services/api/analysis/{voice,footage}.py`, `services/api/prompts/`, docs |
| **B. Media and video** | 2, 6, 7, 10, 11, 12, 22 | `services/api/analysis/{media,song,markers}.py`, `services/api/{packs,captions,project,render}.py`, `packages/composition/**` except `edits.ts`, `services/render/**` |
| **C. Frontend** | 13, 14, 15, 19, 20, 21, 23 | `apps/web/**`, `packages/composition/src/edits.ts` (+ its test) |

Each lane has its own tests under `services/api/tests/test_<module>.py` or next to its TS files, so test files never collide either.

**Start-up order (10:00)**

1. Lane A does Task 1 and Task 3 first (about 30–40 min) and pushes them. **The shared contracts (`shared/limits.json`, `models.py`, `types.ts`, the fixture project) are frozen after that.** A change to them is announced to all lanes and made only by Lane A.
2. Meanwhile Lane B runs the Remotion spike (Task 2) and Lane C builds the design system (Task 13). Neither needs the contracts.
3. After Task 3 lands, B and C pull and continue.

**Working alone until 13:00.** Every lane can test without the others: Lane A uses `FakeLlm` and fake services; Lane B uses the fixture project and recorded API fixtures; Lane C uses `?fake=1` (a scripted `JobView`) and the fixture project in the Player.

**Dependencies between lanes**

| Needs | From | Before task |
| --- | --- | --- |
| `lyrics.normalise`, `repeated_block` | A (Task 8) | B Task 7 (fake it with a local stub until then) |
| `build_project`, `validate_project` | B (Task 10) | A Tasks 16, 18; C Task 19 parity test |
| `<Clip>` composition | B (Task 11) | C Task 20 (Player) |
| `render_clip` + render service | B (Task 12) | A Task 16 |
| Edit routes | A (Task 18) | C Tasks 20–21 save/actions (use fake responses until then) |

**Git.** Everyone works on `main` of `origin` (GitHub), pulling with `git pull --rebase` before every commit and pushing after each finished task. Small commits. From 13:00 run that lane's tests before pushing. Sessions on the same laptop each use their own git worktree (`superpowers:using-git-worktrees`) so they don't share a working folder.

**13:00 integration (Task 16).** Lane A leads; B and C stop new work, pull, and fix what breaks in their own files until one real job runs end to end.

**Kick-off prompt for a lane session:** "Read `CLAUDE.md`, the spec and this plan. You are Lane X. Execute your lane's tasks in order with superpowers:executing-plans. Only edit files your lane owns. Pull before you start each task; commit and push after each."

---

### Task 1: Repo hygiene and doc updates (Tibi)

**Files:**
- Modify: `.env.example`, `.gitignore`, `CLAUDE.md`, `docs/product.md`, `docs/architecture.md`, `docs/editing-rules.md`, `docs/editor.md`, `docs/caption-style.md`, `docs/hackathon.md`, `docs/planner-spec.md`, `docs/services.md`
- Create: `package.json`, `library/README.md` (kept out of git via `.gitignore` except the README)

**Interfaces:**
- Produces: npm workspaces root; `library/` folder convention: `library/songs/*.wav|mp3`, `library/lyrics/<song-name>.txt`, `library/footage/*.mp4`.

- [ ] **Step 1: Move keys out of `.env.example`.** Copy every non-empty value from `.env.example` into `.env` (create it if missing; UTF-8 without BOM). Then blank every value in `.env.example`, remove `CAPTION_FONT`, add `RENDER_URL=http://localhost:3100` and `API_BASE=http://localhost:8000`. Check: `git diff .env.example` shows no key material. Tell the user to rotate the three keys if `.env.example` was ever pushed.
- [ ] **Step 2: `.gitignore`.** Add `library/*`, `!library/README.md`, `*.mov`. Check: `git check-ignore library/x.mp4` prints the path.
- [ ] **Step 3: Root `package.json`** with `"private": true`, `"workspaces": ["apps/web", "packages/composition", "services/render"]`.
- [ ] **Step 4: Update docs to the spec** (spec section "Doc updates after approval"): 4 clips, user length 20–40 + AI's pick 20–50, max 3 per part, English reasons, Remotion rendering (ASS rules removed from `caption-style.md`, keep font pool/colours/presets), editor is core and follows the design system, flattened `project.json` shape from this plan in `editor.md`, `CLAUDE.md` stack + layout (from "File structure" above) + link to the design system + fix duplicate rule 6 and `refrencut/s`, `hackathon.md` schedule and owners from this plan. Old `caption_style.font` "Anton" examples become "Poppins ExtraBold".
- [ ] **Step 5: Commit** `git add -A . ':!.env' && git commit -m "chore: repo hygiene, docs match the approved design"`; then `git status --short` shows `.env` untracked-ignored.

### Task 2: Remotion render spike (Media) — GATE

**Files:**
- Create: `packages/composition/` (package.json, `src/index.ts`, `src/Root.tsx`, `src/Spike.tsx`), `services/render/spike.ts`

**Interfaces:**
- Produces: a measured number: seconds to render a 30 s 1080×1920 clip. Written to `docs/superpowers/plans/spike-result.md`.

- [ ] **Step 1:** Make a 30 s proxy from a `library/footage` file: `ffmpeg -i <in> -t 30 -vf scale=-2:1080 -c:v libx264 -g 15 -an -preset veryfast proxy.mp4`.
- [ ] **Step 2:** `Spike.tsx`: 900 frames at 30 fps; four `<Sequence>`s of 7.5 s each, each an `<OffthreadVideo>` of the proxy at different `startFrom`, `objectFit: cover`, a CSS `scale` keyframe on each cut, and one caption line in Poppins ExtraBold loaded with `@font-face` from `fonts/`.
- [ ] **Step 3:** `spike.ts`: `bundle()` once, `selectComposition`, `renderMedia({codec: "h264", concurrency: null})`, print elapsed ms. Run `npx tsx services/render/spike.ts`.
- [ ] **Step 4: Decide.** ≤ 75 s per 30 s clip → continue with Remotion as planned. Slower → set `concurrency` to the CPU count and retry once; still slower → stop and tell the team: keep the Player for the editor and replace Task 12's renderer with an ffmpeg export (re-plan Task 12 only). Record the number and decision in `spike-result.md`, commit.

### Task 3: Shared contracts (Tibi, with Media reviewing)

**Files:**
- Create: `shared/limits.json` (exact content above), `services/api/pyproject.toml`, `services/api/config.py`, `services/api/models.py`, `packages/composition/src/types.ts`, `packages/composition/src/limits.ts`
- Test: `services/api/tests/test_models.py`, `packages/composition/src/types.test.ts`

**Interfaces:**
- Produces (Python): `config.LIMITS: dict`, `config.OUT: Path`, `config.DATA: Path`, `config.FONTS: Path`, `config.LIBRARY: Path`, `config.FONT_POOL: dict[str, dict]` (family → fonts.json entry), `models.Project` (+ nested models named `CaptionStyle`, `Adjustment`, `ShotPlacement`, `Effect`, `CaptionLine`, `Word`, `Audio`, `Markers`, `Section`, `Meta`), `models.Part/Style/PackId/LookId/EffectType/Transition` (Literal types), `models.JobView` and its parts, `models.SongAnalysis{bpm, duration, beats, beat_positions, downbeats, sections, peaks}`, `models.WordTiming{w, start, end, line}`, `models.Shot{id, footage, start, end, score, subject_x, tags}`, `models.Moment{start, part, lyric, energy}`, `models.ClipPlan{why, part, start, length, style, prefer_tags, reason, tiktok_caption}`, `models.PlanSet{clips: list[ClipPlan]}`, `models.CaptionStyle.validate` rejects unknown fonts and non-`#RRGGBB` colours.
- Produces (TS): `Project` and the literal types exactly as in "Shared contracts"; `LIMITS` typed from the JSON.

- [ ] **Step 1: Failing tests.**

```python
def test_caption_style_rejects_unknown_font():
    with pytest.raises(ValidationError): CaptionStyle(font="Comic Sans", highlight="#FFE500", text="#FFFFFF", outline="#000000")
def test_caption_style_rejects_bad_hex():
    with pytest.raises(ValidationError): CaptionStyle(font="Anton", highlight="yellow", text="#FFFFFF", outline="#000000")
def test_caption_style_default_is_poppins_extrabold():
    assert CaptionStyle().font == "Poppins ExtraBold" and CaptionStyle().highlight == "#FFE500"
def test_project_roundtrip(sample_project_dict):  # fixture: tests/fixtures/project.json, a valid 2-shot project
    assert Project.model_validate(sample_project_dict).model_dump(mode="json") == sample_project_dict
def test_limits_loaded():
    assert LIMITS["ai_length"] == [20, 50] and LIMITS["max_same_part"] == 3
```

TS: `types.test.ts` imports `services/api/tests/fixtures/project.json` and asserts it satisfies `Project` (`const p: Project = fixture`) and `LIMITS.speed` equals `[0.5, 2]`.

- [ ] **Step 2:** Run `cd services/api && uv run pytest tests/test_models.py -q` → FAIL (no module).
- [ ] **Step 3:** `uv init`, add deps (`fastapi[standard] pydantic httpx python-multipart google-genai replicate librosa soundfile numpy pytest`), implement `config.py` (loads `.env` from repo root with python-dotenv; paths relative to repo root) and `models.py`. `fonts/fonts.json` is the font pool source.
- [ ] **Step 4:** Run the Python tests and `npx vitest run packages/composition` → PASS.
- [ ] **Step 5: Commit** `feat: shared project contract and limits`.

### Task 4: API skeleton, uploads, jobs, static files (Tibi)

**Files:**
- Create: `services/api/jobs.py`, `services/api/main.py`
- Test: `services/api/tests/test_api.py`

**Interfaces:**
- Consumes: `models.*`, `config.*`.
- Produces:
  - `jobs.Job` (dataclass: `id, status, error, steps, log, song, shots, moments, clips: dict[str, ClipState], order: list[str], sorted, caption_style, clip_length, started_at`), `jobs.create_job(...) -> Job`, `jobs.get(job_id) -> Job`, `jobs.log(job, msg: str)`, `jobs.set_step(job, key, state)`, `jobs.running() -> Job | None`, `jobs.view(job) -> JobView`.
  - Routes: `POST /jobs` (multipart: `song` file, `lyrics` text or `lyrics_file`, `footage` files[], `clip_length` int, `caption_style` JSON string; or `library_song`, `library_lyrics`, `library_footage[]` names) → `{"job_id"}`; `GET /jobs/{id}` → `JobView`; `GET /library` → `{songs, lyrics, footage}` names; `GET /fonts/{file}` and `GET /fonts.json` from `fonts/`; `GET /files/{job_id}/{path}` from `out/<job_id>/` (with HTTP range support via `FileResponse`); CORS for `http://localhost:3000`.
  - `main.start_pipeline: Callable[[Job], Awaitable[None]]`, a module attribute the tests replace with a no-op.

- [ ] **Step 1: Failing tests.**

```python
def test_create_job_saves_inputs_and_returns_id(client, tmp_paths): ...  # files land in data/<id>/song.wav, lyrics.txt, footage/*.mp4
def test_rejects_wrong_file_types(client): r = post_job(song=("a.flac", ...)); assert r.status_code == 400 and "song" in r.json()["detail"]
def test_rejects_clip_length_outside_20_40(client): assert post_job(clip_length=45).status_code == 422
def test_rejects_unknown_font(client): assert post_job(caption_style='{"font":"Comic Sans"}').status_code == 422
def test_second_job_while_running_is_409(client): post_job(); assert post_job().status_code == 409
def test_lyrics_normalised_to_comma_below(client): post_job(lyrics="Ţine-mă aşa"); assert read_lyrics() == "Ține-mă așa"
def test_job_view_shape(client): v = client.get(f"/jobs/{jid}").json(); assert [s["key"] for s in v["steps"]] == ["song","lyrics","footage","plan","render","judge"]
def test_library_job_uses_library_files(client, library_fixture): ...
```

- [ ] **Step 2:** Run `uv run pytest tests/test_api.py -q` → FAIL.
- [ ] **Step 3:** Implement. Accepted types: song `.wav/.mp3`, footage `.mp4/.mov`, lyrics `.txt`. Lyrics pass through `lyrics.normalise` (Task 8 owns it; create the function here if Task 8 hasn't landed: ş→ș, ţ→ț, Ş→Ș, Ţ→Ț). Step labels: "Analysing song", "Timing lyrics", "Watching footage", "Planning clips", "Rendering", "Judging". A job counts as running until status is `done` or `failed`.
- [ ] **Step 4:** Tests PASS. Manual: `uv run fastapi dev main.py`, `curl localhost:8000/library`.
- [ ] **Step 5: Commit** `feat(api): jobs, uploads, static files`.

### Task 5: LLM client and planner (Tibi)

**Files:**
- Create: `services/api/llm.py`, `services/api/planner.py`, `services/api/prompts/planner.md`
- Test: `services/api/tests/test_planner.py`, `services/api/tests/fakes.py` (`FakeLlm` returning queued responses)

**Interfaces:**
- Consumes: `models.Moment`, `models.Shot`, `models.PlanSet`, `models.ClipPlan`, `config.LIMITS`.
- Produces:
  - `llm.Llm` protocol: `generate_json(self, *, tag: str, prompt: str, schema: type[T], files: list[Path] = [], debug_dir: Path) -> T`. Saves `debug/<tag>.prompt.md` and `debug/<tag>.response.json`. Parse/validation failure → one retry with the error appended → `LlmError`.
  - `llm.GeminiLlm(model: str, api_key: str)`: `google-genai`, `response_mime_type="application/json"`, `response_schema=schema`; uploads `files` with `client.files.upload` and waits until `ACTIVE`.
  - `llm.load_prompt(name: str, **vars) -> str` (`string.Template.substitute` on `prompts/<name>.md`).
  - `planner.plan_clips(llm, *, moments: list[Moment], shots: list[Shot], user_length: int, debug_dir: Path) -> PlanSet` (always 4 valid plans; never raises).
  - `planner.validate_plans(raw: PlanSet, moments, user_length) -> PlanSet`, `planner.default_plans(moments, user_length) -> PlanSet`.

- [ ] **Step 1: Failing tests.**

```python
def test_valid_answer_passes_through(moments): ...  # 4 plans, starts equal to moments, clip 4 length 34 kept
def test_bad_json_retries_then_uses_default(moments): llm = FakeLlm(["nope", "still nope"]); ps = plan_clips(llm, ...); assert ps == default_plans(moments, 30)
def test_start_snaps_to_nearest_candidate(moments): assert validate_plans(plans(starts=[47.9, ...]), moments, 30).clips[0].start == 47.21
def test_clips_1_to_3_use_user_length_clip_4_clamped(moments): ps = validate_plans(plans(lengths=[25, 25, 25, 70]), moments, 30); assert [c.length for c in ps.clips] == [30, 30, 30, 50]
def test_max_three_per_part(moments): ps = validate_plans(plans(parts=["chorus"]*4), moments, 30); assert Counter(c.part for c in ps.clips)["chorus"] <= 3
def test_wrong_number_of_plans_padded_from_default(moments): assert len(validate_plans(plans(n=2), moments, 30).clips) == 4
def test_prompt_and_response_saved(tmp_path, moments): plan_clips(FakeLlm([good]), ..., debug_dir=tmp_path); assert (tmp_path/"planner.prompt.md").exists()
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement. Rebalance: when a part exceeds `max_same_part`, replace the lowest-ranked extra plan's moment with the highest-energy moment of an unused part. Default plans: first chorus/normal, last chorus/hype, pre-chorus+chorus/calm, best-energy moment of another part/normal at 30 s (AI's pick); reasons are short English templates. `prompts/planner.md` follows `docs/planner-spec.md` (why first, only given starts/tags, variety in part and style, English reason, TikTok caption in the song's language, one example answer, the rules from `editing-rules.md` pasted under "Rules"); variables `$moments`, `$shots`, `$user_length`, `$rules`.
- [ ] **Step 4:** Tests PASS.
- [ ] **Step 5: Commit** `feat(api): planner with validation and fallback`.

### Task 6: Media tools: proxies, thumbnails, motion (Media)

**Files:**
- Create: `services/api/analysis/media.py`
- Test: `services/api/tests/test_media.py` (generates a 6 s test video with `ffmpeg -f lavfi -i testsrc2`)

**Interfaces:**
- Produces: `probe_duration(path: Path) -> float`; `make_proxy(src: Path, dst: Path) -> Path` (scale long side 1080, H.264 `-g 15 -keyint_min 15`, `-an`, `-preset veryfast`, `-crf 20`, `+faststart`); `prepare_song(src: Path, dst_wav: Path) -> Path` (44.1 kHz stereo WAV); `thumbnail(src: Path, t: float, dst: Path) -> Path` (320 px wide JPEG); `motion_scan(src: Path) -> list[float]` (energy per second, 0–1, from frame-difference: `ffmpeg -vf "select='gt(scene,0)',metadata=print"` or `tblend=difference` + `signalstats` YAVG); `extract_frames(src, times, dst_dir) -> list[Path]`.

- [ ] **Step 1: Failing tests.** `test_proxy_has_short_gop_and_no_audio` (ffprobe: no audio stream, height ≤ 1080 or width ≤ 1080 on the long side); `test_thumbnail_written`; `test_motion_scan_len_matches_seconds` (6 values, all in [0,1]); `test_probe_duration_close` (abs diff < 0.1).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement with `subprocess.run([...], check=True)`; never pass Windows paths inside filter strings. **Step 4:** PASS. **Step 5: Commit** `feat(media): proxies, thumbnails, motion scan`.

### Task 7: Song analysis and markers (Media)

**Files:**
- Create: `services/api/analysis/song.py`, `services/api/analysis/markers.py`
- Test: `services/api/tests/test_song.py`, `services/api/tests/test_markers.py`, fixture `tests/fixtures/allin1.json` (a recorded allin1 output; record one real call from `library/` on first run and commit it)

**Interfaces:**
- Consumes: `models.SongAnalysis`, `models.WordTiming`, `models.Moment`, `lyrics.repeated_block` (Task 8).
- Produces:
  - `song.analyse_song(wav: Path, debug_dir: Path) -> SongAnalysis` (Replicate allin1; model version string in the constant `ALLIN1_MODEL`, looked up on replicate.com; result cached to `out/<job>/analysis/song.json`; any failure → `analyse_song_fallback`).
  - `song.analyse_song_fallback(wav: Path) -> SongAnalysis` (librosa `beat_track`; downbeats every 4th beat starting at the strongest-onset phase; sections empty).
  - `song.waveform_peaks(wav: Path, n: int = 800) -> list[float]` (0–1).
  - `markers.kicks_snares(beats, beat_positions) -> tuple[list[float], list[float]]` (positions 1,3 → kicks; 2,4 → snares).
  - `markers.ensure_chorus(song: SongAnalysis, words: list[WordTiming], lyrics_lines: list[str]) -> SongAnalysis` (no `chorus` label → mark the time span of the most repeated lyric block as `chorus` sections, snapped to downbeats).
  - `markers.find_moments(song: SongAnalysis, words: list[WordTiming], energy: list[float]) -> list[Moment]` (one moment per chorus, pre-chorus+chorus, verse, bridge section start snapped to a downbeat; plus a `hook` moment at the downbeat before the first word of each chorus when it differs from the chorus start by ≥ 1 beat; `lyric` = first sung line after the start; `energy` = mean song RMS over the next 8 s, 0–1).
  - `markers.snap(t: float, grid: list[float]) -> float`.

- [ ] **Step 1: Failing tests.** `test_kicks_are_positions_1_and_3`; `test_snap_picks_nearest`; `test_moments_start_on_downbeats(allin1_fixture)`; `test_prechorus_chorus_moment_starts_at_prechorus`; `test_no_chorus_uses_repeated_lyrics` (allin1 fixture with labels changed to `verse` → at least one `chorus` moment at the repeated block's first word downbeat); `test_fallback_when_replicate_fails(monkeypatch)` (replicate raises → beats non-empty, downbeats every 4th).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5: Commit** `feat(analysis): song structure, markers, moments`.

### Task 8: Lyrics, vocals and word timing (Tibi)

**Files:**
- Create: `services/api/lyrics.py`, `services/api/analysis/voice.py`
- Test: `services/api/tests/test_lyrics.py`, `services/api/tests/test_voice.py` (recorded ElevenLabs alignment JSON fixture)

**Interfaces:**
- Produces: `lyrics.normalise(text: str) -> str`; `lyrics.lines(text: str) -> list[str]` (non-empty, stripped); `lyrics.repeated_block(lines) -> tuple[int, int] | None` (start/end line index of the most repeated block of ≥ 2 consecutive lines); `voice.isolate_vocals(wav: Path, dst: Path) -> Path` (ElevenLabs audio isolation; failure → returns `wav`); `voice.align_words(audio: Path, lyrics_text: str) -> list[WordTiming]` (ElevenLabs forced alignment; each word tagged with its lyric line index by walking the lines in order, so a repeated chorus gets separate timings); `voice.vocal_peaks(vocals: Path) -> list[float]` (RMS envelope at 20 ms hops; peaks above mean + 2·std, at least 0.5 s apart).

- [ ] **Step 1: Failing tests.**

```python
def test_normalise_cedilla(): assert normalise("ŞŢşţ") == "ȘȚșț"
def test_lines_skip_blank(): assert lines("a\n\n b \n") == ["a", "b"]
def test_repeated_block_finds_chorus(): assert repeated_block(["v1","c1","c2","v2","c1","c2"]) == (1, 2)
def test_align_keeps_english_words_unchanged(alignment_fixture): assert "Tonight" in [w.w for w in words]
def test_repeated_lines_timed_separately(alignment_fixture): firsts = [w for w in words if w.w == "Ține-mă"]; assert len(firsts) == 2 and firsts[0].start < firsts[1].start
def test_alignment_failure_raises_clear_error(monkeypatch): ...  # VoiceError("Lyric timing failed: …")
```

- [ ] **Step 2:** FAIL. **Step 3:** Implement with httpx against `https://api.elevenlabs.io/v1/audio-isolation` and `/v1/forced-alignment`, header `xi-api-key`. **Step 4:** PASS. **Step 5: Commit** `feat(analysis): lyrics, vocals, word timing`.

### Task 9: Footage analysis with Gemini (Tibi)

**Files:**
- Create: `services/api/analysis/footage.py`, `services/api/prompts/footage.md`
- Test: `services/api/tests/test_footage.py`

**Interfaces:**
- Consumes: `llm.Llm`, `media.motion_scan`, `media.probe_duration`, `models.Shot`.
- Produces: `footage.analyse_footage(llm, files: list[Path], debug_dir: Path) -> list[Shot]` (one Gemini call per file on its proxy; any failure for a file → `motion_shots(file)`); `footage.motion_shots(file: Path) -> list[Shot]` (split where motion jumps, score = mean motion, `subject_x=0.5`, tags `[]`); `footage.split_long(shots: list[Shot], max_len: float = 4.0) -> list[Shot]` (ids `<file-stem>-<n>`); shots tagged `dark` or `blurry` get score × 0.3.

- [ ] **Step 1: Failing tests.** `test_split_long_makes_chunks_at_most_4s` (a 10 s shot → 3 shots, contiguous, unique ids); `test_gemini_failure_falls_back_to_motion` (FakeLlm raising → shots non-empty, tags empty); `test_shots_clamped_to_file_duration` (Gemini end 99 s on a 60 s file → 60); `test_dark_shots_downscored`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. Prompt per `planner-spec.md` "Footage analyst", tags list from there plus `vlog`, `selfie`, `dancing`; `$duration` variable. **Step 4:** PASS. **Step 5: Commit** `feat(analysis): footage shots via Gemini with motion fallback`.

### Task 10: Packs, captions and `build_project` (Media)

**Files:**
- Create: `services/api/packs.py`, `services/api/captions.py`, `services/api/project.py`
- Test: `services/api/tests/test_project.py`, `services/api/tests/test_captions.py`, `services/api/tests/test_packs.py`

**Interfaces:**
- Consumes: `models.*`, `markers.snap`, `config.LIMITS`.
- Produces:
  - `packs.PACKS: dict[PackId, Pack]`, `packs.LOOKS: dict[LookId, Adjustment]`, `packs.assign(index: int) -> tuple[PackId, LookId]` (0→punch/punchy, 1→flash/cold, 2→cinematic/film, 3→minimal/warm; variants rotate). `Pack` fields: `punch: float` (per-cut punch-in), `transitions: list[Transition]` (cycled per cut), `beat_effects: list[EffectType]` (alternated on snares in chorus sections), `build_zoom: bool`, `shake_on_vocal_peaks: bool`.
  - `captions.build_lines(words: list[WordTiming], start: float, end: float) -> list[CaptionLine]` (clip time; 2–4 words; break at lyric-line change or gaps > 0.6 s; `y = LIMITS["caption_y"]`; words cut by the clip edges dropped).
  - `project.cut_times(song, start, end, style, sections) -> list[float]` (clip-time cut points on beats: calm 2 bars; normal 1 bar in chorus, 2 bars elsewhere; hype ½ bar in chorus, 1 bar elsewhere; never < `min_cut`; never > `max_shot_bars`).
  - `project.fit_window(song, start: float, length: float) -> tuple[float, float]` (end snapped to a downbeat; if past the song end, move start earlier by whole bars; length stays ≥ 20).
  - `project.build_project(*, job_id, clip_id, plan: ClipPlan, song: SongAnalysis, words, shots: list[Shot], footage_durations: dict[str, float], vocal_peaks, caption_style, pack: PackId, look: LookId, seed: int, ai_pick: bool) -> Project`.
  - `project.validate_project(p: Project, song: SongAnalysis | None = None) -> Project` (clamp every number to `LIMITS`; shots contiguous from 0 to `length`; `footage_start + length*speed ≤ footage_duration`; drop effects outside the clip; when `song` given, snap cut times to beats).

- [ ] **Step 1: Failing tests.**

```python
def test_cuts_on_beats(song): p = build(...); assert all(min(abs(s.clip_t - b) for b in p.markers.beats) < 1e-3 for s in p.shots[1:])
def test_hype_cuts_faster_in_chorus(song): assert len(build(style="hype").shots) > len(build(style="calm").shots)
def test_no_shot_reused_within_clip(song, shots): p = build(...); assert len({s.shot_ref for s in p.shots}) == len(p.shots)
def test_tiny_footage_never_crashes_or_reuses(song): p = build(shots=one_20s_file_split); assert p.shots and len({s.shot_ref for s in p.shots}) == len(p.shots) and all(s.speed >= 0.5 for s in p.shots)
def test_fit_window_moves_start_back_near_song_end(song): s, e = fit_window(song, song.duration - 10, 40); assert e <= song.duration and e - s >= 20 and s in song.downbeats
def test_first_shot_is_strongest_preferred(song, shots): assert build(prefer_tags=["artist_face"]).shots[0].shot_ref == best_artist_face_id
def test_four_packs_differ(): assert len({(p.punch, tuple(p.transitions), tuple(p.beat_effects)) for p in PACKS.values()}) == 4
def test_one_effect_per_beat(song): ts = [round(e.t, 3) for e in build().effects if e.type != "build_zoom"]; assert len(ts) == len(set(ts))
def test_captions_2_to_4_words_and_comma_below(words): assert all(2 <= len(l.words) <= 4 or is_line_end(l) for l in build_lines(words, 47.2, 77.2))
def test_validate_clamps_speed_and_punch(project): p = validate_project(project.model_copy(update=...speed 5, punch 0.5)); assert p.shots[0].speed == 2.0 and p.shots[0].punch == 0.15
def test_fades_random_but_seeded(song): assert build(seed=1).audio == build(seed=1).audio
```

- [ ] **Step 2:** FAIL. **Step 3:** Implement. Shot filling: walk cuts in order; candidates = unused shots with `duration ≥ cut_len`, ranked by (has a preferred tag, score); none long enough → longest unused shot with `speed = max(0.5, shot_len / cut_len)`; all used → re-split the longest used shot's unused remainder (still never the same footage moment). `crop_x = subject_x`, `crop_y = 0.5`. Effects: punch-in on every cut with the pack's punch; pack beat effects on snares inside chorus sections (alternating, skipping beats that already have a cut transition); `build_zoom` over the last 2–4 s before a chorus start when it is inside the clip; `shake` on vocal peaks only for packs that have it (duration 0.2, intensity 0.5); no speed change on shots tagged `artist_face` or `closeup`. Fades: seeded random: `fade_in` 0 or 0.4, `fade_out` 0 or 0.8. `effects_enabled` all true. `meta.edited_by="ai"`.
- [ ] **Step 4:** PASS. **Step 5: Commit** `feat(project): build project.json from a plan`.

### Task 11: Remotion composition (Media)

**Files:**
- Create: `packages/composition/src/{timing.ts,fonts.ts,Clip.tsx,ShotLayer.tsx,Captions.tsx,Grade.tsx,Root.tsx,index.ts}` (replace the spike files)
- Test: `packages/composition/src/timing.test.ts`

**Interfaces:**
- Consumes: `Project`, `LIMITS`.
- Produces: `<Clip project assetBase fontBase />` (registered in `Root.tsx` as composition id `"Clip"` with `calculateMetadata` → `durationInFrames = round(length * fps)`, width/height from the project); `timing.punchScale(tInShot: number, punch: number): number` (1+punch at 0 easing out to 1 over 0.3 s); `timing.effectTransform(effects, t: number, enabled, seed): {scale: number; rotateDeg: number; translateX: number; blurPx: number; flashOpacity: number}`; `timing.activeWordIndex(line, t: number): number`; `timing.gradeFilter(adj: Adjustment): string` (CSS filter string); `timing.audioVolume(t, length, fadeIn, fadeOut): number`; `fonts.useFont(family, fontBase)` (loads the `fonts.json` entry with `FontFace` + `delayRender`/`continueRender`).

- [ ] **Step 1: Failing tests.** `punchScale(0, 0.12) === 1.12`, `punchScale(0.3, 0.12) === 1`; `effectTransform` with a shake at 1.0 s: `|rotateDeg| ≤ 2` everywhere in [1.0, 1.2] and `0` at 1.3; disabled type → identity; `build_zoom` scale ≤ 1.15; `activeWordIndex` returns −1 before the first word; `audioVolume(0, 30, 0.4, 0)` = 0 and `audioVolume(0.4, 30, 0.4, 0)` = 1; `gradeFilter` of all-zero adjustment = `"none"`.
- [ ] **Step 2:** `npx vitest run` → FAIL.
- [ ] **Step 3:** Implement. Each shot = `<Sequence from durationInFrames>` with `<OffthreadVideo src={assetBase/footage} startFrom={footage_start*fps} playbackRate={speed} muted>` covering 1080×1920 (`objectFit: cover`, `objectPosition: crop_x crop_y`), wrapped in a div with the punch + effect transform. Transitions: flash = white overlay 0.1 s; whip = translateX + blur over 0.25 s; zoom = extra punch 0.1. `Grade` = CSS filter on the video layer (not captions) + vignette radial-gradient overlay + grain (SVG `feTurbulence` overlay re-seeded each frame, opacity = grain × 0.25). `Captions` = one line at a time at `y`, font family/size from `fonts.json` (size × width/1080), uppercase, `paint-order: stroke fill`, `-webkit-text-stroke` 6.5 px outline colour; words before/at the active word in `highlight`, rest in `text`; max width 80% of frame, centred. Audio = `<Audio src={assetBase/audio.src} startFrom={song_start*fps} volume={f => audioVolume(...)}>`.
- [ ] **Step 4:** Tests PASS; `npx remotion studio packages/composition/src/index.ts` with the Task 3 fixture project shows shots, punch-ins, captions in sync.
- [ ] **Step 5: Commit** `feat(composition): render project.json`.

### Task 12: Render service and client (Media)

**Files:**
- Create: `services/render/src/server.ts`, `services/render/package.json`, `services/api/render.py`
- Test: `services/api/tests/test_render.py` (integration, marked `@pytest.mark.render`, needs the service running)

**Interfaces:**
- Produces: `POST http://localhost:3100/render` body `{project: Project, assetBase: string, fontBase: string, outPath: string}` → `{ok: true, ms}` or `{ok: false, error}`; renders one at a time (in-process queue); bundles once at startup. `render.render_clip(project: Project, out_path: Path) -> Path` (httpx, timeout 300 s, raises `RenderError` with the service error); renders to `clip.tmp.mp4` then renames to `clip.mp4`.

- [ ] **Step 1:** Failing test `test_render_fixture_project_makes_mp4` → ffprobe: 1080×1920, 30 fps, duration within 0.1 s of `length`, has audio.
- [ ] **Step 2:** Run `uv run pytest -m render` → FAIL. **Step 3:** Implement (`renderMedia` codec `h264`, `crf 18`, `concurrency` from the spike). **Step 4:** PASS. **Step 5: Commit** `feat(render): Remotion render service`.

### Task 13: Design-system tokens and components (Frontend)

**Files:**
- Create: `apps/web` (create-next-app, TypeScript, Tailwind, app router), `apps/web/app/globals.css`, `apps/web/components/ds/{CtaButton,Pill,Toggle,Slider,DropZone,Header,ColorField,Card}.tsx`, `apps/web/app/ds/page.tsx` (gallery)
- Test: `apps/web/components/ds/ds.test.tsx` (vitest + testing-library)

**Interfaces:**
- Produces: Tailwind colours `void, panel, surface, control, subtle (border), primary (text), muted (text), purple, blue, yellow`, and `bg-grad-export`; components:
  - `CtaButton({children, disabled, onClick})`: `grad-export`, `text-primary`; disabled → `bg-control text-muted`.
  - `Pill({active, children, onClick})`: inactive `bg-control text-muted`; active `bg-surface` + 1.5 px purple border + `text-primary`.
  - `Toggle({on, onChange, label})`: track `bg-void` + 1 px `subtle` border; thumb `#6E6E7A` off, `yellow` on.
  - `Slider({value, min, max, step, onChange, format})`: 3 px `control` track, `blue` fill, 14 px `yellow` thumb, yellow value badge with `void` bold text while dragging.
  - `DropZone({accept, multiple, onFiles, label, children})`: `panel`, dashed `subtle` border, purple border on drag-over, click opens the file picker.
  - `Header({left, center, right})`: 48 px, `surface`, bottom 1 px `subtle`.
  - `ColorField({value, onChange})`: shadcn popover with picker + hex input.
  - `Card({selected, children})`: `surface`, 1 px `subtle`; selected → 2 px solid yellow.

- [ ] **Step 1: Failing tests.** Toggle thumb class contains `bg-yellow` when on and not when off; Pill active has `border-purple`; CtaButton disabled has no gradient class; Slider shows the badge text from `format(value)` while pointer is down; DropZone calls `onFiles` on drop.
- [ ] **Step 2:** FAIL. **Step 3:** Implement; tokens as CSS variables in `globals.css` mapped in the Tailwind theme; font: Inter for UI, `font-variant-numeric: tabular-nums` for timecodes. **Step 4:** PASS; `/ds` page shows every component in every state and matches `docs/web_video_editor_ui_color_system.md` side by side. **Step 5: Commit** `feat(web): design-system tokens and components`.

### Task 14: New job screen (Frontend)

**Files:**
- Create: `apps/web/app/page.tsx`, `apps/web/components/newjob/{CaptionStylePanel,CaptionPreview,FontSelect}.tsx`, `apps/web/lib/api.ts`
- Test: `apps/web/components/newjob/newjob.test.tsx`

**Interfaces:**
- Consumes: ds components; `GET /fonts.json`, `GET /fonts/{file}`, `POST /jobs`.
- Produces: `api.createJob(form: NewJobForm) -> Promise<{job_id: string}>`, `api.getJob(id) -> Promise<JobView>`, `api.getLibrary()`; `NewJobForm = {song: File | string; lyrics: string; footage: (File | string)[]; clipLength: number; captionStyle: CaptionStyle}` (a `string` means a library name).

- [ ] **Step 1: Failing tests.** Generate disabled until song, lyrics and ≥ 1 footage; clip length slider bounds 20 and 40, default 30; picking preset "Neon" sets highlight `#39FF14`, text `#FFFFFF`, outline `#000000`; font default "Poppins ExtraBold"; preview text "ȚINE-MĂ APROAPE" with first word in highlight colour; a 409 from the API shows "A job is already running".
- [ ] **Step 2:** FAIL. **Step 3:** Implement the layout from the spec sketch (left: inputs; right: caption style with 9:16 preview on `void`). Presets exactly as in `docs/caption-style.md`. On success → `router.push(/jobs/<id>)`. **Step 4:** PASS + manual: drop files from `library/`, Generate reaches the API. **Step 5: Commit** `feat(web): new job screen`.

### Task 15: Generating and Results screens (Frontend)

**Files:**
- Create: `apps/web/app/jobs/[id]/page.tsx`, `apps/web/components/job/{StepBar,LiveWaveform,LiveLog,ShotStrip,ClipCard,ResultsGrid}.tsx`, `apps/web/lib/fake-job.ts` (scripted `JobView` sequence for development without the API: `?fake=1`)
- Test: `apps/web/components/job/job.test.tsx`

**Interfaces:**
- Consumes: `api.getJob` (poll every 2 s until `done`/`failed`), `JobView`.
- Produces: `ClipCard({clip, rank, onEdit, onVariant})`.

- [ ] **Step 1: Failing tests.** While not `sorted`, cards render in `clips` order; once `sorted`, by score desc with ranks `#1…`; AI's pick card shows a yellow pill "AI's pick · 42s"; variant card shows "variant of #2" instead of a score; status `updating` shows "Updating…" over the player; copy button writes `tiktok_caption` to the clipboard; `failed` job shows `error`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement per the spec sketches. `LiveWaveform`: canvas; peaks draw in left to right as they arrive, `rgba(110,58,255,0.45)`; sections as `surface` bands with labels; beats as 6 px yellow dots; a blue scan line moves while status is `analysing`. Log: newest line in `text-primary`, others `muted`. Cards: 9:16 `<video controls>` on `void`, download link `GET /jobs/{id}/clips/{clip}/download`. **Step 4:** PASS + manual with `?fake=1`. **Step 5: Commit** `feat(web): live job and results screens`.

### Task 16: Pipeline end to end (all three, 13:00)

**Files:**
- Create: `services/api/pipeline.py`
- Modify: `services/api/main.py` (wire `start_pipeline` to `pipeline.run_job` as a background task; add `GET /jobs/{id}/clips/{clip}/download`)
- Test: `services/api/tests/test_pipeline.py` (all external services faked through a `Services` object)

**Interfaces:**
- Produces: `pipeline.Services` dataclass (`llm: Llm`, `analyse_song`, `isolate_vocals`, `align_words`, `render_clip` callables — real by default, fakes in tests); `async pipeline.run_job(job: Job, services: Services = REAL) -> None`.

Order (log lines in plain English at each arrow): copy song to `out/<job>/song.wav` + proxies + thumbnails (song step active) → in parallel threads: `analyse_song`, `isolate_vocals`+`align_words` (lyrics step), `analyse_footage` (footage step) → `ensure_chorus`, markers, `find_moments` → `plan_clips` (plan step) → for each plan in order: `assign(i)`, `build_project`, write `project.v0.json` + `project.json`, `render_clip`, clip status `ready` (render step) → judge (Task 17; until then mark judge step `skipped` and `sorted=true`) → `done`. Any exception in a step that has a fallback → log and continue; in alignment → captions empty, log "Lyric timing failed, clips have no captions"; in render of one clip → that clip `failed`, others continue; anything else → job `failed` with a readable `error`.

- [ ] **Step 1: Failing tests.** `test_fake_run_makes_4_ready_clips`; `test_clip_4_is_ai_pick`; `test_allin1_failure_still_makes_4_clips` (Review Focus 2); `test_render_failure_marks_only_that_clip_failed`; `test_log_is_plain_english_and_nonempty_per_step`; `test_project_files_written` (`project.v0.json` == `project.json` at the end).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS, then the **real run**: start API, render service and web; create a job from `library/`; 4 clips play in Results. Fix what breaks. **Step 5: Commit** `feat: end-to-end pipeline` — from here `main` must always work.

### Task 17: Judge and final sort (Tibi)

**Files:**
- Create: `services/api/judge.py`, `services/api/prompts/judge.md`
- Modify: `services/api/pipeline.py`
- Test: `services/api/tests/test_judge.py`

**Interfaces:**
- Produces: `judge.judge_clip(llm, mp4: Path, facts: dict, debug_dir: Path) -> tuple[float, str]` (Gemini watches the MP4; facts: hook in first 2 s, cut count, caption coverage %, part, length; score 0–10 + English reason; failure → `(None, plan reason)`); `judge.sort_clips(job) -> None` (score desc, `None` last, variants placed right after their original).

- [ ] **Step 1: Failing tests.** Score clamped to 0–10; failure leaves `score None` and keeps the planner's reason; sort puts `None` last and keeps variant adjacency; judging runs per clip as soon as it is ready, but `sorted` becomes true only after all 4.
- [ ] **Step 2:** FAIL. **Step 3:** Implement; re-plan below 6 is **not** in this task. **Step 4:** PASS. **Step 5: Commit** `feat: Gemini judge and ranking`.

### Task 18: Server edit actions, save, variants (Tibi)

**Files:**
- Create: `services/api/edits.py`
- Modify: `services/api/main.py`
- Test: `services/api/tests/test_edits.py`

**Interfaces:**
- Consumes: `project.build_project`, `project.validate_project`, `render.render_clip`, the job's cached analysis (`out/<job>/analysis/*.json`).
- Produces:
  - `edits.move_moment(p, start) -> Project`, `edits.set_length(p, length) -> Project`, `edits.set_style(p, style) -> Project` (rebuild cuts/shots/effects; keeps caption style, look, crop of shots that survive), `edits.reset(job_id, clip_id) -> Project` (`project.v0.json`), `edits.make_variant(job, clip_id) -> str` (new clip id `<clip>-v<n>`; different moment if another part exists, next pack/look via `assign`, new seed; `variant_of=clip_id`, `score None`).
  - Routes: `GET /jobs/{id}/clips/{clip}/project`; `PUT …/project` (body Project → `validate_project` → write `project.v<N+1>.json` + `project.json`, `edited_by="human"`, clip status `updating`, background re-render; if a re-render for that clip is running, only the newest saved version renders next) → saved Project; `POST …/actions/{move_moment|set_length|set_style|reset}` body `{value}` → Project (not saved); `POST …/variant` → `{clip_id}` (rendered in background, appears in `JobView.clips` right after the original).

- [ ] **Step 1: Failing tests.** Save increments version and keeps v0; save clamps a speed of 9 to 2; two quick saves render only the latest; `move_moment` snaps to a moment start; `set_length(45)` on a user clip clamps to 40, on the AI pick allows 45; variant differs from the original in pack and look; reset returns v0 content.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5: Commit** `feat(api): editor actions, save, variants`.

### Task 19: Editor edit functions in TypeScript (Frontend)

**Files:**
- Create: `packages/composition/src/edits.ts`
- Test: `packages/composition/src/edits.test.ts`

**Interfaces:**
- Produces (all pure, `(p: Project, …) => Project`, each ends with `normalize`): `normalize(p)` (same clamps as `validate_project`, plus cut snapping to `p.markers.beats` when `snap` is true); `nudgeCut(p, shotIndex, beats: -1 | 1, snap = true)`; `slip(p, shotId, deltaSec)`; `moveCrop(p, shotId, x, y)`; `setSpeed(p, shotId, speed)`; `setFrameBlend(p, shotId, on)`; `setPunch(p, shotId, punch)`; `swapShot(p, shotId, shot: {shot_ref, footage, start, end})`; `setTransition(p, shotId, t: Transition)`; `toggleEffectType(p, type, on)`; `setEffect(p, effectId, {intensity?, duration?})`; `deleteEffect(p, effectId)`; `setLook(p, look, adjustment)`; `setAdjustment(p, key, value)`; `setFade(p, which: "in" | "out", seconds)`; `fixWord(p, lineId, wordIndex, {w?, start?, end?})`; `setCaptionStyle(p, style)`.

- [ ] **Step 1: Failing tests** reusing the Task 3 fixture: `nudgeCut(+1)` moves the cut exactly one beat and the next shot's start follows; nudge never makes a shot shorter than `min_cut`; `slip` can't go past `footage_duration`; `setSpeed(5)` → 2; `swapShot` rejects a shot already used in the clip (returns `p` unchanged); `setPunch(0.5)` → 0.15; `fixWord` keeps words ordered and inside the line; every function returns a new object (input unchanged). Plus a parity test: Python `validate_project` and TS `normalize` give the same output for `tests/fixtures/out_of_range_project.json` (compare against a committed expected JSON produced by Python).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5: Commit** `feat(edits): pure editor actions`.

### Task 20: Editor shell: layout, Player, timeline, store (Frontend)

**Files:**
- Create: `apps/web/app/jobs/[id]/edit/[clip]/page.tsx`, `apps/web/lib/editor-store.ts`, `apps/web/components/editor/{EditorHeader,ToolRail,Stage,Inspector,Timeline,TimelineRuler,TrackVideo,TrackText,TrackFx,TrackAudio}.tsx`
- Test: `apps/web/lib/editor-store.test.ts`

**Interfaces:**
- Consumes: `edits.*`, `<Clip>` via `@remotion/player`, `api` (`getProject`, `saveProject`, `action`, `variant`, `getJob`).
- Produces: zustand store `useEditor` with `project, past: Project[], future: Project[], selection: {kind: "shot" | "caption" | "effect" | null; id: string | null}, snap: boolean, safeZone: boolean, tool: RailItem, apply(fn: (p) => Project), undo(), redo(), select(sel), save(), runAction(name, value)`.

- [ ] **Step 1: Failing tests.** `apply` pushes to `past` and clears `future`; `undo`/`redo` restore exactly; `runAction` replaces the project and is undoable; `save` sends the current project and sets `project` to the server's validated version.
- [ ] **Step 2:** FAIL. **Step 3:** Implement the 5-zone layout with the exact sizes (header 48, rail+drawer 280, inspector 320, timeline 260; stage flexible on `void`). Player: `inputProps={{project, assetBase, fontBase}}`, controls hidden, own transport + timecode `00:04.12 / 00:30.00`; Space = play/pause, Ctrl+Z/Ctrl+Shift+Z, Ctrl+S = save. Timeline rows VIDEO / TEXT / FX / AUDIO; ruler with timecodes; playhead = 1.5 px blue line with yellow cap, draggable to scrub; selected block = 2 px yellow frame + yellow trim handles (dragging a handle = `nudgeCut` per beat crossed); unselected = 1 px `subtle`; audio row draws the song waveform for the clip window in purple with yellow beat dots and section labels; magnet toggles `snap`; zoom slider scales px/sec. Header: undo/redo, title "CLIP #N · PART", "1080p · 30fps", Export (`grad-export`) = save then download when the card is `ready`. Safe-zone overlay: TikTok UI areas (bottom 15 %, right 12 %) as translucent `void` over the stage.
- [ ] **Step 4:** PASS + manual: open a clip from Results, play, scrub, select, undo.
- [ ] **Step 5: Commit** `feat(web): editor shell`.

### Task 21: Editor drawers and inspector (Frontend)

**Files:**
- Create: `apps/web/components/editor/drawers/{MediaDrawer,AudioDrawer,TextDrawer,TransitionsDrawer,EffectsDrawer,SpeedDrawer,AdjustDrawer}.tsx`, `apps/web/components/editor/inspector/{ShotInspector,CaptionInspector,EffectInspector}.tsx`
- Test: `apps/web/components/editor/editor-panels.test.tsx`

**Interfaces:**
- Consumes: `useEditor`, `edits.*`, `JobView.shots`, `JobView.moments`, `JobView.looks`.

Drawer contents exactly as in the spec's rail table; inspector per selection as in the spec. Style change asks first ("This replaces your hand edits to cuts and effects") when `edited_by === "human"`. File menu: Save, Export, Make another version, Reset to AI version.

- [ ] **Step 1: Failing tests.** Media drawer filters by tag pill and sorts by score; clicking a shot with a shot selected calls `swapShot`; Speed slider is 0.5–2 with badge "1.5×"; Adjust sliders use the `adjustment` limits; caption word edit updates the TEXT row; style change with human edits opens the confirm dialog; effects toggle per type flips `effects_enabled`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. Build order (drop from the end if late, per the spec): Media/swap → crop → effects/transitions → Adjust/look → Text (font/colours, safe zone) → Audio (moment, length, fades) → Effects/style → caption word fix → caption timing → slip → speed → speed-ramp curve presets (`Normal`, `Montage`, `Hero`, `Bullet` as pills; curve box with blue stroke and yellow nodes; ramp curves are stored as `speed` keyframes only if time allows — otherwise the pills are hidden).
- [ ] **Step 4:** PASS + manual: every control changes the preview instantly; Save updates the Results card after re-render.
- [ ] **Step 5: Commit** `feat(web): editor tools`.

### Task 22: Quality pass on real footage (Media, 17:00–19:00)

**Files:**
- Modify: `services/api/packs.py`, `services/api/project.py`, `packages/composition/src/*`, `docs/editing-rules.md` (record what was learned)

- [ ] **Step 1:** Run a job on two `library/` songs. Watch all 8 clips with sound. Write a list in `docs/superpowers/plans/quality-notes.md`: off-beat cuts, caption drift, bad crops, packs that look alike, ugly grades.
- [ ] **Step 2:** For each item, change the rule in `editing-rules.md` first, then `packs.py`/`project.py`/composition. Add a test to `test_project.py` or `timing.test.ts` for each rule change.
- [ ] **Step 3:** Re-run the same job; compare. Tests pass. **Step 4: Commit** `polish: tune packs, looks, captions on real footage`.

### Task 23: Load demo (Tibi + Frontend, nice to have)

**Files:**
- Modify: `apps/web/app/page.tsx`, `services/api/main.py` (already supports library names)
- Test: add to `newjob.test.tsx`: "Load demo" fills song, lyrics, footage from `GET /library` (first song, its matching `.txt`, all footage) and enables Generate.

- [ ] Steps: failing test → implement a secondary Pill "Load demo" → pass → commit `feat(web): load demo from library`.

### Task 24: Gemini effects pass (only if everything else is solid)

**Files:**
- Create: `services/api/prompts/effects.md`, `services/api/effects_ai.py`
- Test: `services/api/tests/test_effects_ai.py`

**Interfaces:**
- Produces: `effects_ai.place_effects(llm, project: Project, debug_dir) -> list[Effect]` (input per `docs/planner-spec.md` "Effects"; output validated with `validate_project`; failure → keep code-rule effects).
- [ ] Steps: failing tests (junk answer keeps the original effects; two effects on one beat → one kept; values clamped) → implement → pass → enable behind `EFFECTS_AI=1` env flag → commit.

### Task 25: Golden run and backup (everyone, 19:00–21:00)

- [ ] **Step 1:** Fresh restart of all three services from the README commands in `CLAUDE.md` ("Commands": `uv run fastapi dev main.py`, `npm run dev -w apps/web`, `npm run start -w services/render`). Update that section with the exact commands.
- [ ] **Step 2:** Golden run on the demo song; time it end to end and note cost (Gemini + Replicate) in `docs/hackathon.md` for the "cost per song" question.
- [ ] **Step 3:** Screen-record the full flow (New job → Generating → Results → edit a clip → export) as the backup video. Keep the golden run's `out/<job>` folder.
- [ ] **Step 4:** Phone hotspot test: one job over the hotspot.
- [ ] **Step 5:** All tests: `cd services/api && uv run pytest -q` and `npx vitest run` → PASS. Commit `chore: golden run notes`. Code freeze at 21:00.
