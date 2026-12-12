# Refrencut: design

Date: 12 Dec 2026 · Status: draft for approval

This document records the decisions made in the brainstorm. Where it disagrees with an older doc in `docs/`, this one wins. The older docs get updated to match after approval (see "Doc updates" at the end).

## Intent

A label marketer uploads a song, its lyrics and raw footage. A few minutes later they get **4 vertical clips** that look like a professional editor made them for TikTok: they open on the hook, cut on the beat, carry karaoke captions in the artist's language and each has its own look. They can then open any clip in a CapCut-style editor and change anything the AI did, with instant preview.

**Why:** labels need a constant stream of short videos and sit on hours of footage nobody has time to cut. Generic clippers are built for talking heads. Refrencut understands songs (chorus, beats, sung lyrics) and makes good variants cheap.

**Who uses it:** the presenter on stage, and label marketers / CEOs trying it at our table without anyone explaining it.

## Goals

- Clips that look **catchy and professional from the first version**. This is the core of the product.
- Every cut on a real beat, captions in sync with the singing.
- 4 clips that differ from each other: different part of the song (max 2–3 on the same part), different effect pack, different colour look.
- Immediate, visible feedback while the job runs; clips appear one by one.
- A CapCut-style editor where every AI decision can be changed by hand, with instant preview.
- UI: dark, minimal, modern, "artist" feel, close to CapCut / Edits / TikTok's editor. Sliders easy to use, editor clean and intuitive.

## Non-goals

- Posting to TikTok, accounts, payments, cancel button, several jobs at once.
- Mobile layout (web app on a laptop; mobile is roadmap).
- Predicting views. The score is an explained guess.
- Watermark / artist logo.

## Anti-goals (failure even if it works)

- Clips that look like a template: same effects everywhere, effects stacked, effects on every beat.
- Preview in the editor that differs from the downloaded MP4.
- Off-beat cuts or captions out of sync.
- A screen that sits silent for more than a few seconds while the job runs.
- Wrong Romanian letters (ş ţ instead of ș ț).

## Constraints

- Hackathon rules: no code before 10:00 on 12 Dec; code freeze 21:00; `main` always works from 13:00. Team of 3.
- Everything runs on one Windows laptop. AI via external APIs only: Gemini Flash (`gemini-3.8-flash`) for every LLM task, allin1 on Replicate, ElevenLabs forced alignment. No Claude API.
- Budget about $10–20 for the event.
- Remotion is free for teams of up to 3. If the organiser uses its buy option, the buyer needs a Remotion company licence. Mention it in the submission.

## Approaches considered (rendering)

The deciding requirement: editor changes must show **instantly**, and the editor preview must match the export.

| Approach | Trade-off |
| --- | --- |
| **A. Remotion (chosen)** | One React composition renders `project.json`. The Remotion Player shows it live in the browser; a Node render service renders the same composition to MP4. Preview = export. Effects and captions are CSS/canvas, far easier than ffmpeg. Cost: slower render than ffmpeg, long footage needs short proxy files, docs about ASS/ffmpeg rendering must be rewritten. |
| B. Browser preview + ffmpeg export | Fast export, keeps current docs, but every effect and caption is built twice and preview drifts from export. Keyframed zooms and shakes in ffmpeg are slow to get right. |
| C. Everything in the browser | Rejected: clips must render during the job with no browser open, and in-browser MP4 export with audio is fragile. |

**Chosen: A.** First task at 10:00 is a 30-minute spike: render one 30 s, 1080×1920 clip from `library/` with Remotion and time it. If 4 clips can't render in roughly 5 minutes total, keep the Remotion Player for the editor and fall back to ffmpeg for export only (approach B for export).

## Architecture

```
apps/web (Next.js + Tailwind + shadcn/ui + Remotion Player)
   │  REST + polling (2 s), live log
services/api (FastAPI, Python 3.12, uv)
   pipeline: analysis → proxies → planner → build project.json → render → judge
   │  HTTP: "render this project.json"
services/render (Node, @remotion/renderer)   ← new
   renders the shared composition to MP4
packages/composition (React, Remotion)       ← new, shared by web + render
   <Clip project={...}/>: video track, transforms, keyframes, effects, grade, captions, audio
```

- **`project.json` stays the single source of truth** (as in `editor.md`). Python builds and edits it; the composition only reads it.
- **Proxies.** During analysis, every selected shot is cut from its source file into a short 1080p-wide H.264 proxy (all-keyframe or short GOP) with ffmpeg. The composition plays proxies, never the original long files. This keeps seeking fast in both preview and render.
- **Captions** are React components using the font pool via `@font-face` from `fonts/`. ASS is no longer used. The caption-style rules (font pool, `size` per font, colours, outline ~6–7 px, safe area) still apply.
- **Render** is called by the pipeline once per clip as soon as its project is built, so clips arrive one by one.

## The flow

### 1. New job

- Drag and drop **or** browse: song (`.wav`/`.mp3`), footage (`.mp4`, one or many, short or long), lyrics (paste into a box or a `.txt` file).
- **Clip length** chosen by the user (20–40 s, slider or presets).
- **Caption style** before generation: font from the pool + colour presets/picker, with live 9:16 preview (as in `caption-style.md`).
- Generate. Locked while a job runs (only one job at a time).
- Nice to have: **"Load demo"** button that fills everything from `library/`.

### 2. Generating (live)

Opens immediately. Shows:
- Step timeline: Analysing song → Timing lyrics → Watching footage → Planning clips → Rendering → Judging.
- An animated waveform of the song, in the app's look, that fills in as analysis runs; the detected chorus/sections light up on it.
- Plain-English live log ("Chorus found at 0:47", "Splitting concert.mp4 into 23 shots", "Plan 2: hype, last chorus").
- Shot thumbnails appearing as footage is scored.
- Clip cards appear as each clip finishes rendering; the user can start watching before all 4 are done.

### 3. Results

- 4 clips, shown **in arrival order** while rendering, **sorted by judge score once all are done**.
- Each card: 9:16 player, score (e.g. 8.4/10), one-line reason in **English**, TikTok caption with copy button, the part of the song used, download (one MP4), **Make another version**, **Edit**.
- The planner-chosen-length clip is marked: its duration is highlighted in a different colour with the label **"AI's pick"**.

### 4. Editor (CapCut-style)

Layout: preview in the centre, tool panel on the side, multi-row timeline at the bottom. Dark theme, large simple sliders.

Timeline rows: video shots, captions, effects, song waveform with beat markers (beats, downbeats, kicks, snares, vocal peaks, sections). Edits snap to beat markers unless snapping is off.

**All** of these controls are in scope:
- Swap shot (library filtered by Gemini's tags, sorted by score), nudge cut ±1 beat, slip, move crop, speed per shot (0.5×–2×)
- Move moment (another chorus/hook, lyric line shown per option), length, style (calm/normal/hype; asks before overwriting hand edits)
- Effects on/off per type, colour look preset, fade-in / fade-out toggles
- Caption word fix (text and timing), caption font + colours from the pool, safe-zone overlay
- Make another version, Reset to AI version
- Download (1080p MP4)

Every change updates the Remotion Player instantly. **Save overwrites** the clip in Results (a new `project.vN.json` is written; `project.v0.json` stays as the AI original for Reset). Export renders the saved project with the Node render service.

## How clips are made

### Counting and lengths

- **4 clips per job.** Clips 1–3 use the **user's chosen length**. Clip 4 uses a length the **planner chooses** (max 50 s): it picks the song section it thinks works best and the length follows the section.
- A "part of the song" is one of: pre-chorus + chorus, chorus, hook, a verse, bridge hook. **At most 2–3 of the 4 clips may use the same part.**
- The planner picks the start (from candidate downbeats code gives it) and the section; code snaps start and end to downbeats. When a user length doesn't fit a section exactly, code extends or trims to the nearest downbeat.

### Footage

- Gemini watches each footage file and returns shots `{start, end, score, subject_x, tags}`; the ffmpeg motion scan backs it up (and replaces it if Gemini fails).
- Short files are used as one or a few shots; **long files are split into shots and only the strongest parts are kept**.
- Expected footage: vlog, studio, behind the scenes, random camera roll, sometimes concert. Tune tags and scoring for these, not just concerts.
- **Within one clip a shot is never used twice. Across clips, the same shot may be reused.**
- Crop 9:16 around `subject_x`; centre crop if no subject; blurred-background fill as last resort.

### Effects and looks

- Effects come from **code rules** first (decided in the brainstorm), following `editing-rules.md`: one hit per beat, keyframed values, no full-clip stacking, colour grade last, no speed ramps on lip-sync shots.
- **Each clip gets its own effect pack and its own colour look.** No effect is mandatory. The 4 packs are designed so they look clearly different (e.g. one punchy zoom pack, one flash/whip pack, one smooth/cinematic pack, one minimal pack), each with its own grade (contrast, temperature, saturation, vignette, grain).
- Later (after the core works): Gemini effects pass (`prompts/effects.md`) chooses where effects go; code still clamps everything.
- Effects that are hard to build are the first to drop if time runs out (shake, warm halo, directional blur).
- Audio: the song from the clip start. Fade-in / fade-out applied at random per clip, togglable in the editor.

### Captions

- The lyrics exactly as given, in whatever language the artist sings (Romanian, English, mixed). Never translated, never transcribed. Normalise ş/ţ → ș/ț.
- Word-by-word karaoke highlight, 2–4 words per line, timed by ElevenLabs forced alignment, inside TikTok's safe area.
- Font and colours: the job's caption style, editable per clip in the editor.

### Planner and judge (Gemini)

- Planner returns 4 plans (structured JSON, `why` first): section/part, start, length (fixed for 1–3, chosen for 4), style, preferred tags, reason (English), TikTok caption. Bad JSON → retry once → default plan.
- **Judge** (Gemini, watches the rendered clip or frames + facts): score 0–10 and an English reason. Scores drive the final sort. Below threshold → re-plan once (only if time allows).
- All prompts live in `services/api/prompts/*.md`; every prompt and response saved to `out/<job_id>/debug/`.

## Builder calls (made in review, correct if wrong)

- **Where edits run.** Slider-type edits (crop, speed, nudge, slip, effects on/off, look, fades, caption text/colours) run **in the browser** with small TypeScript functions that snap to the markers already in `project.json` and clamp to `editing-rules.md` limits, so the Player updates instantly. On Save, the browser sends the JSON to Python, which re-validates (snap + clamp) and writes `project.vN.json`. Edits that need the AI or the analysis (Move moment, Length, Style, Make another version, Reset) are server calls that return a new `project.json`.
- **Proxies.** Each footage file gets one full-length proxy (1080 px on the long side, H.264, keyframe every 0.5 s, no audio) right after upload. Composition, preview and render all use proxies, so Swap shot, Slip and speed changes can reach any footage.
- **Results cards** play the rendered MP4. Save starts a background re-render; the card shows "updating" until the new MP4 is ready. Download always serves the latest MP4.
- **Clip 4 length:** 20–50 s.
- **Markers:** kicks = beats 1 and 3, snares = beats 2 and 4 (from allin1 beat positions); vocal peaks = loudness peaks in the ElevenLabs-isolated vocals; sections from allin1. No extra onset detection.

## Decided after review

- **Team split.** Tibi: API, pipeline, Gemini prompts, judge. Media engineer: analysis (allin1, ElevenLabs, Gemini footage, motion scan), proxies, the composition and its effects/looks/captions, the render service. Frontend: New job, Generating and Results screens, the editor.
- **If the editor runs late,** drop in this order: speed, slip, caption timing fix. Swap shot, move crop, effects, look and caption colours stay.
- **Make another version** adds a new card right after the original. It is a code-only variation (different moment, effect pack and look; no Gemini call), so it is fast and cannot fail. It is not re-judged; it shows "variant of #N" instead of a score.
- **Footage size:** expect a few files of 1–3 min each per job. Gemini watches each file whole (no pre-splitting); ~5 min per job is the target.

## Test materials

The user adds songs, footage and lyrics to a `library/` folder in the repo root (gitignored). We develop and validate with it. The optional "Load demo" button reads from it.

## Priorities if time runs short

1. Polished clips end to end (beats, crop, captions, code-rule effects, grades)
2. Editor
3. Effect packs and looks clearly different per variant
4. Judge (scores and sort)

## Left to the builder

- Exact effect packs and grade values, within `editing-rules.md`.
- Visual design details of the UI within the stated look.
- Proxy encoding settings, render concurrency, Remotion version.
- How the live log is streamed (polling is fine).
- How the waveform animation is drawn.

## Doc updates after approval

- `product.md`, `architecture.md`, `editing-rules.md`, `editor.md`: 4 clips, user length + AI's pick, max 50 s, English reasons, Remotion rendering, editor moved from nice-to-have to core, CapCut layout.
- `caption-style.md`: drop the ASS/ffmpeg rendering rules, keep font pool and colours; React captions with `@font-face`.
- `CLAUDE.md`: stack (Remotion, Node render service), repo layout (`services/render`, `packages/composition`, `library/`), duplicate rule 6, render rule 8 wording.
- `hackathon.md`: schedule (Remotion spike first; editor is core), team split.
- `.env.example`: remove the real keys, drop `CAPTION_FONT`.
- `.gitignore`: add `library/`.
