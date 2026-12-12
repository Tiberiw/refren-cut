# Refrencut: design

Date: 12 Dec 2026 · Status: draft for approval

This document records the decisions made in the brainstorm. Where it disagrees with an older doc in `docs/`, this one wins. The older docs get updated to match after approval (see "Doc updates" at the end). **The visual design follows `docs/web_video_editor_ui_color_system.md` (the design system).** Every screen is built from its tokens and component rules.

## Intent

A label marketer uploads a song, its lyrics and raw footage. A few minutes later they get **4 vertical clips** that look like a professional editor made them for TikTok: they open on the hook, cut on the beat, carry karaoke captions in the artist's language, and each has its own look. They can then open any clip in a CapCut-style editor and change anything the AI did, with instant preview.

**Why:** labels need a constant stream of short videos and sit on hours of footage nobody has time to cut. Generic clippers are built for talking heads. Refrencut understands songs (chorus, beats, sung lyrics) and makes good variants cheap.

**Who uses it:** the presenter on stage, and label marketers / CEOs trying it at our table without anyone explaining it.

## Goals

- Clips that look **catchy and professional from the first version**. This is the core of the product.
- Every cut on a real beat, captions in sync with the singing.
- 4 clips that differ from each other: different part of the song (max 2–3 on the same part), different effect pack, different colour look.
- Immediate, visible feedback while the job runs; clips appear one by one.
- A CapCut-style editor where every AI decision can be changed by hand, with instant preview.
- A UI that looks like a modern pro editing tool for viral content: dark, minimal, "artist" feel, built strictly on the design system.

## Non-goals

- Posting to TikTok, accounts, payments, cancel button, several jobs at once.
- Mobile layout. The design system targets a 16:9 desktop browser; mobile is roadmap.
- Predicting views. The score is an explained guess.
- Watermark / artist logo.

## Anti-goals (failure even if it works)

- Clips that look like a template: same effects everywhere, effects stacked, effects on every beat.
- Preview in the editor that differs from the downloaded MP4.
- Off-beat cuts or captions out of sync.
- A screen that sits silent for more than a few seconds while the job runs.
- Wrong Romanian letters (ş ţ instead of ș ț).
- UI that breaks the design system: colours outside the tokens, buttons mixing accent colours, colourful chrome around the video preview.

## Constraints

- Hackathon rules: no code before 10:00 on 12 Dec; code freeze 21:00; `main` always works from 13:00. Team of 3.
- Everything runs on one Windows laptop. AI via external APIs only: Gemini Flash (`gemini-3.8-flash`) for every LLM task, allin1 on Replicate, ElevenLabs forced alignment. No Claude API.
- Budget about $10–20 for the event.
- Remotion is free for teams of up to 3. If the organiser uses its buy option, the buyer needs a Remotion company licence. Mention it in the submission.

## Approaches considered (rendering)

The deciding requirement: editor changes must show **instantly**, and the editor preview must match the export.

| Approach | Trade-off |
| --- | --- |
| **A. Remotion (chosen)** | One React composition renders `project.json`. The Remotion Player shows it live in the browser; a Node render service renders the same composition to MP4. Preview = export. Effects and captions are CSS/canvas, far easier than ffmpeg. Cost: slower render than ffmpeg, footage needs proxy files, docs about ASS/ffmpeg rendering must be rewritten. |
| B. Browser preview + ffmpeg export | Fast export, keeps current docs, but every effect and caption is built twice and preview drifts from export. Keyframed zooms and shakes in ffmpeg are slow to get right. |
| C. Everything in the browser | Rejected: clips must render during the job with no browser open, and in-browser MP4 export with audio is fragile. |

**Chosen: A.** First task at 10:00 is a 30-minute spike: render one 30 s, 1080×1920 clip from `library/` with Remotion and time it. If 4 clips can't render in roughly 5 minutes total, keep the Remotion Player for the editor and fall back to ffmpeg for export only.

## Architecture

```text
apps/web (Next.js + Tailwind + shadcn/ui + Remotion Player)
   │  REST + polling (2 s), live log
services/api (FastAPI, Python 3.12, uv)
   pipeline: proxies → analysis → planner → build project.json → render → judge
   │  HTTP: "render this project.json"
services/render (Node, @remotion/renderer)   ← new
   renders the shared composition to MP4
packages/composition (React, Remotion)       ← new, shared by web + render
   <Clip project={...}/>: video track, transforms, keyframes, effects, grade, captions, audio
```

- **`project.json` is the single source of truth** (as in `editor.md`). Python builds it; the editor edits it; the composition only reads it.
- **Proxies.** Each footage file gets one full-length proxy right after upload (1080 px on the long side, H.264, keyframe every 0.5 s, no audio). Composition, preview and render use only proxies, so seeking is fast and Swap shot, Slip and speed changes can reach any footage.
- **Captions** are React components using the font pool via `@font-face` from `fonts/`. ASS is no longer used. The caption-style rules (font pool, `size` per font, colours, outline ~6–7 px, safe area) still apply.
- **Render** is called by the pipeline once per clip as soon as its project is built, so clips arrive one by one.
- **Where edits run.** Slider-type edits (crop, speed, nudge, slip, effects on/off, look, fades, caption text/colours) run **in the browser** with small TypeScript functions that snap to the markers in `project.json` and clamp to `editing-rules.md` limits, so the Player updates instantly. On Save, the browser sends the JSON to Python, which re-validates (snap + clamp) and writes `project.vN.json`. Edits that need the AI or the analysis (Move moment, Length, Style, Make another version, Reset) are server calls that return a new `project.json`.
- **Markers:** kicks = beats 1 and 3, snares = beats 2 and 4 (allin1 beat positions); vocal peaks = loudness peaks in the ElevenLabs-isolated vocals; sections from allin1. No extra onset detection.

## Visual design system

Source: `docs/web_video_editor_ui_color_system.md`. Summary of what every screen uses:

**Tokens** (defined once as Tailwind theme colours / CSS variables, never hard-coded hex in components)

| Token | Hex | Used for |
| --- | --- | --- |
| `bg-void` | `#0B0B0E` | Behind the 9:16 preview stage; app background; toggle tracks |
| `bg-panel` | `#121217` | Side panels, inspector, timeline, drop zones |
| `bg-surface` | `#1A1A22` | Header bar, cards, thumbnails, timeline blocks, active pills |
| `bg-control` | `#24242E` | Inactive pills, slider tracks, secondary icon buttons |
| `border-subtle` | `#2C2C38` | 1 px dividers, unselected clip borders, grid lines |
| `text-primary` | `#F4F4F6` | Labels, icons, timecodes |
| `text-muted` | `#8A8A98` | Inactive labels, metadata |
| `accent-purple` | `#6E3AFF` | Active tool indicator, active pill border, waveform fill |
| `accent-blue` | `#1E40AF` | Playhead line, slider fill, curve stroke |
| `grad-export` | `#6E3AFF → #1E40AF`, 135° | The one primary CTA on a screen |
| `accent-yellow` | `#FFD60A` | Precision highlights only: selection frame, playhead cap, beat dots, toggle thumb, slider thumb and value badge |

**Component rules (apply everywhere)**

- **Single-colour discipline:** a button, pill or badge never mixes accent colours.
- **Primary CTA:** `grad-export` with `text-primary`, no yellow. Only one per screen.
- **Pills:** inactive = `bg-control` + `text-muted`; active = `bg-surface` + 1.5 px `accent-purple` border + `text-primary`.
- **Selection:** selected item = 2 px solid `accent-yellow` frame (plus yellow trim handles on timeline clips); unselected = 1 px `border-subtle`.
- **Toggles:** track always `bg-void` with `border-subtle`; thumb grey `#6E6E7A` when off, `accent-yellow` when on.
- **Sliders:** 3 px `bg-control` track, `accent-blue` fill up to the thumb, 14 px `accent-yellow` thumb, `accent-yellow` value badge with dark bold text while dragging.
- **Playhead:** 1.5 px `accent-blue` line with an `accent-yellow` cap on the ruler.
- **Waveform:** `rgba(110, 58, 255, 0.45)` fill; beat markers as 6 px `accent-yellow` dots on the centre line.
- **Video first:** the preview always sits on `bg-void` with nothing colourful around it.

**Not the same thing:** the caption colours inside the video (default highlight `#FFE500`, chosen by the user) are content, not UI. They are never constrained by the UI tokens, and UI yellow is never used inside the video.

## The screens

All four screens share the 48 px top header bar (`bg-surface`, 1 px `border-subtle` bottom): app mark on the left, a step indicator or project title in the centre, and that screen's primary CTA on the right.

### 1. New job

```text
+----------------------------------------------------------------------------------+
| [R] Refrencut                    New job                          [ Generate ▸ ] | header, Generate = grad-export
+---------------------------------------------+------------------------------------+
| SONG        [ drop .wav/.mp3 or browse ]    |  CAPTION STYLE                     |
|             ▁▃▆█▆▃▁ song.wav  3:12          |  +-----------+                     |
| LYRICS      [ paste text  |  drop .txt ]    |  |  9:16     |  Font  [Poppins XB v]|
| FOOTAGE     [ drop .mp4s or browse ]        |  | ȚINE-MĂ   |  Presets (o)(o)(o)(o)|
|             [thumb][thumb][thumb] +         |  | APROAPE   |  Highlight [■ #FFE500]|
| CLIP LENGTH 20s ──────o────── 40s   [30s]   |  +-----------+  Text / Outline     |
|                               [Load demo]   |                                    |
+---------------------------------------------+------------------------------------+
```

- Drop zones are `bg-panel` with a dashed `border-subtle`; on drag-over the border turns `accent-purple`. Each also opens the file browser on click.
- Song: `.wav`/`.mp3`, shows a small purple waveform once loaded. Lyrics: paste or `.txt`. Footage: `.mp4`, one or many, short or long, shown as thumbnails on `bg-surface`.
- **Clip length** slider (design-system slider, 20–40 s) with the value badge.
- **Caption style** panel: font dropdown (each option in its own font), colour presets as swatch pills (active = purple border), colour picker popover with hex field, live 9:16 preview on `bg-void` (as in `caption-style.md`).
- **Generate** is the screen's single `grad-export` button. Disabled (`bg-control`, `text-muted`) until song, lyrics and footage are present, and while a job runs (one job at a time).
- **Load demo** (nice to have): a secondary pill that fills everything from `library/`.

### 2. Generating (live)

```text
+----------------------------------------------------------------------------------+
| [R] Refrencut      ● Song  ● Lyrics  ◐ Footage  ○ Plan  ○ Render  ○ Judge        |
+----------------------------------------------------------------------------------+
|  ▁▂▅▇█▇▅▂▁▂▅▇██▇▅▂▁  (purple waveform, chorus regions lit, yellow beat dots,      |
|  ──────[ CHORUS ]─────────[ CHORUS ]──   blue scan line sweeping across)         |
+-----------------------------------------+----------------------------------------+
| LIVE LOG                                | CLIPS                                  |
| 0:04  Tempo 124 BPM                     | [ 9:16 #1 ] [ rendering… ] [ … ] [ … ] |
| 0:21  Chorus found at 0:47              |                                        |
| 0:38  Splitting concert.mp4 → 23 shots  | SHOTS                                  |
| 0:52  Plan 2: hype, last chorus         | [th][th][th][th][th][th]               |
+-----------------------------------------+----------------------------------------+
```

- Opens immediately after Generate. Nothing on screen is silent for more than a few seconds.
- **Step indicator** in the header: done steps `text-primary` with a purple dot, the current one animated, pending ones `text-muted`.
- **Animated waveform** across the top: purple fill that draws in as the song is analysed, chorus/sections lit as `bg-surface` bands with labels, beat dots appearing in yellow, a blue scan line moving while analysis runs.
- **Live log** in plain English, timestamps in `text-muted`, newest line highlighted.
- **Shot thumbnails** appear as footage is scored. **Clip cards** appear as each clip finishes; clicking one plays it. When all 4 are done, the screen moves to Results.

### 3. Results

```text
+----------------------------------------------------------------------------------+
| [R] Refrencut                  4 clips · song.wav                                |
+----------------------------------------------------------------------------------+
|  #1 8.6        #2 8.1         #3 7.4         #4 7.0                               |
|  +--------+    +--------+     +--------+     +--------+                           |
|  |  9:16  |    |  9:16  |     |  9:16  |     |  9:16  |                           |
|  +--------+    +--------+     +--------+     +--------+                           |
|  Chorus 30s    Pre+chorus 30s Verse 30s      [AI's pick · 42s]                    |
|  reason…       reason…        reason…        reason…                              |
|  caption [⧉]   caption [⧉]    caption [⧉]    caption [⧉]                          |
|  [Edit][↓][+]  [Edit][↓][+]   [Edit][↓][+]   [Edit][↓][+]                         |
+----------------------------------------------------------------------------------+
```

- 4 cards in one row (`bg-surface`, 1 px `border-subtle`; hovered or playing card gets the yellow selection frame). Each plays its rendered MP4 on `bg-void`.
- Shown **in arrival order** while rendering, **sorted by judge score once all are done**.
- Each card: rank and score (e.g. `#1 · 8.6`), song part and length, one-line reason in **English**, TikTok caption with copy button, **Edit**, **Download** (one MP4), **Make another version**.
- **AI's pick:** the planner-chosen clip's length is shown in an `accent-yellow` pill with dark text, labelled "AI's pick".
- **Make another version** adds a new card right after the original: a code-only variation (different moment, effect pack and look; no Gemini call). It is not re-judged and shows "variant of #N" instead of a score.
- After an editor Save, the card shows "updating" until the re-rendered MP4 is ready. Download always serves the latest MP4.

### 4. Editor

Follows the design system's workstation layout exactly (16:9 desktop):

```text
+---------------------------------------------------------------------------------------+
| [R]  File Edit View  [↶][↷]        CLIP #2 · PRE+CHORUS · 1080p 30fps      [Export ▸] |  48 px
+------+-------------------+---------------------------------------+---------------------+
| Media| [shot][shot]      |                                       | INSPECTOR           |
| Audio| [shot][shot]      |            +-----------+              | (context-sensitive) |
| Text | filtered by tags  |            |   9:16    |              |                     |
| Trans| sorted by score   |            |   STAGE   |              |  Speed  ───o───     |
| FX   |                   |            +-----------+              |  Blend  [  (o)]     |
| Speed|                   |       [▶]  00:04.12 / 00:30.00         |                     |
| Adjst|                   |                                       |                     |
+------+-------------------+---------------------------------------+---------------------+
| [▶] 00:04.12                                     [Snap ⌁] [Safe zone] [− ──o── +]       |
| 00:00      00:02      00:04▼     00:06      00:08      00:10                            |
| VIDEO   [ shot 1 ][====== shot 2 (yellow frame) ======][ shot 3 ][ shot 4 ]             |
| TEXT    [ ȚINE-MĂ ][ APROAPE ]      [ ... ]                                             |
| FX      [punch]    [flash]      [build-up zoom ───────]                                 |
| AUDIO   ▁▃▆█▆▃▁▃▆█▆▃▁ (purple) · · · · · · (yellow beat dots)  [fade in] [fade out]     |
+---------------------------------------------------------------------------------------+
```

Zones (sizes from the design system): header 48 px · left rail + drawer 280 px · centre stage flexible · right inspector 320 px · bottom timeline 260 px.

**Left tool rail → drawer contents**

| Rail item | Drawer |
| --- | --- |
| Media | The job's shots as a 2-column bin, filtered by Gemini tags, sorted by score. Click or drag onto the selected timeline clip = **Swap shot**. |
| Audio | **Move moment** (list of choruses/hooks with their lyric line), **Length**, fade-in / fade-out toggles. |
| Text | Caption font from the pool, colour presets + picker, safe-zone overlay toggle. |
| Transitions | Transition type per cut (none / flash / whip / zoom) for the selected cut. |
| Effects | **Style** (calm / normal / hype; asks before overwriting hand edits), effect pack, effects on/off per type. |
| Speed | Opens the Speed inspector for the selected shot. |
| Adjust | Colour **look** preset, plus sliders for exposure, contrast, saturation, temperature, vignette, grain. |

**Right inspector** (what's selected decides what shows)

- Video clip selected: **Move crop** (x/y), **Speed** 0.5×–2× slider with frame-blend toggle, **Slip**, **Nudge cut ±1 beat** buttons, punch-in strength.
- Caption line selected: word text fix and word timing (nudge start/end).
- Effect selected: type, intensity slider, duration; delete.

**Timeline** (`bg-panel`): ruler with timecodes, rows for **video**, **text/captions**, **FX**, **audio** (song waveform + beat markers, sections). Magnet button = beat snapping (on by default). Zoom slider. Selected block = yellow frame + yellow trim handles. Dragging a cut snaps to beats.

**Header:** undo / redo (in-browser history of edits), clip title and song part in the centre, fixed "1080p · 30fps" label, **Export** (`grad-export`) = save + render + download the 1080p MP4. A Save action (Ctrl+S and in the File menu) overwrites the clip in Results (writes `project.vN.json`; `project.v0.json` stays the AI original). File menu also holds **Make another version** and **Reset to AI version**.

Every change updates the Remotion Player instantly.

**If the editor runs late,** drop in this order: speed ramp curve presets (see calls), speed, slip, caption timing fix. Swap shot, move crop, effects, look and caption colours stay.

## How clips are made

### Counting and lengths

- **4 clips per job.** Clips 1–3 use the **user's chosen length** (20–40 s). Clip 4 uses a length the **planner chooses** (20–50 s): it picks the song section it thinks works best and the length follows the section.
- A "part of the song" is one of: pre-chorus + chorus, chorus, hook, a verse, bridge hook. **At most 2–3 of the 4 clips may use the same part.**
- The planner picks the start (from candidate downbeats code gives it) and the section; code snaps start and end to downbeats. When a user length doesn't fit a section exactly, code extends or trims to the nearest downbeat.

### Footage

- Expect a few files of 1–3 min each per job: vlog, studio, behind the scenes, camera roll, sometimes concert. Tune tags and scoring for all of these, not just concerts.
- Gemini watches each file whole and returns shots `{start, end, score, subject_x, tags}`; the ffmpeg motion scan backs it up (and replaces it if Gemini fails).
- Short files are used as one or a few shots; **long files are split into shots and only the strongest parts are kept**.
- **Within one clip a shot is never used twice. Across clips, the same shot may be reused.**
- Crop 9:16 around `subject_x`; centre crop if no subject; blurred-background fill as last resort.

### Effects and looks

- Effects come from **code rules** first, following `editing-rules.md`: one hit per beat, keyframed values, no full-clip stacking, colour grade last, no speed changes on lip-sync shots.
- **Each clip gets its own effect pack and its own colour look.** No effect is mandatory. Four packs that look clearly different: punchy zoom, flash/whip, smooth/cinematic, minimal. Each has its own grade (contrast, temperature, saturation, vignette, grain).
- Later (after the core works): Gemini effects pass (`prompts/effects.md`) chooses where effects go; code still clamps everything.
- Hard-to-build effects are the first to drop if time runs out (shake, warm halo, directional blur).
- Audio: the song from the clip start. Fade-in / fade-out applied at random per clip, togglable in the editor.

### Captions

- The lyrics exactly as given, in whatever language the artist sings (Romanian, English, mixed). Never translated, never transcribed. Normalise ş/ţ → ș/ț.
- Word-by-word karaoke highlight, 2–4 words per line, timed by ElevenLabs forced alignment, inside TikTok's safe area.
- Font and colours: the job's caption style, editable per clip in the editor.

### Planner and judge (Gemini)

- Planner returns 4 plans (structured JSON, `why` first): song part, start, length (fixed for 1–3, chosen for 4), style, preferred tags, reason (English), TikTok caption. Bad JSON → retry once → default plan.
- **Judge** (Gemini, watches the rendered clip or frames + facts): score 0–10 and an English reason. Scores drive the final sort. Below threshold → re-plan once (only if time allows).
- All prompts live in `services/api/prompts/*.md`; every prompt and response saved to `out/<job_id>/debug/`.

## Team split

- **Tibi:** API, pipeline, Gemini prompts, judge.
- **Media engineer:** analysis (allin1, ElevenLabs, Gemini footage, motion scan), proxies, the composition and its effects/looks/captions, the render service.
- **Frontend:** design-system tokens and components first, then New job, Generating, Results, Editor.

## Test materials

The user adds songs, footage and lyrics to a `library/` folder in the repo root (gitignored). We develop and validate with it. The optional "Load demo" button reads from it.

## Priorities if time runs short

1. Polished clips end to end (beats, crop, captions, code-rule effects, grades)
2. Editor
3. Effect packs and looks clearly different per variant
4. Judge (scores and sort)

## Calls made in this design (correct if wrong)

- **Generate uses `grad-export`.** The design system reserves the gradient for Export; I read it as "the single primary CTA", so on New job it's Generate and in the editor it's Export.
- **Export label is fixed at "1080p · 30fps".** The design system sketch shows a resolution/fps selector with 60 fps; we render only 1080p 30 fps today, so it's a label, not a dropdown.
- **Speed ramp curve.** The design system's Speed inspector shows a velocity curve with presets (Normal, Hero, Bullet…). `editor.md` had ramps as "Later". The inspector layout includes it, but it's built last and is the first thing dropped; constant speed + frame blend comes first.
- **Menus** (File, Edit, View) hold only actions we have: Save, Export, Make another version, Reset, Undo/Redo, Safe zone, Snap. No "Tools" menu.
- **Transitions** (none / flash / whip / zoom per cut) are a rail item because the design system has one; they map to the existing effects in `editing-rules.md`.

## Left to the builder

- Exact effect packs and grade values, within `editing-rules.md`.
- Typography (the design system doesn't specify a font; use one clean sans plus tabular numbers for timecodes), icon set, spacing and motion details within the design system.
- Proxy encoding details, render concurrency, Remotion version.
- How the live log is streamed (polling is fine) and how the waveform animation is drawn.

## Doc updates after approval

- `product.md`, `architecture.md`, `editing-rules.md`, `editor.md`: 4 clips, user length + AI's pick, max 50 s, English reasons, Remotion rendering, editor moved from nice-to-have to core, editor layout from the design system.
- `caption-style.md`: drop the ASS/ffmpeg rendering rules, keep font pool and colours; React captions with `@font-face`.
- `CLAUDE.md`: stack (Remotion, Node render service), repo layout (`services/render`, `packages/composition`, `library/`), link to the design system, fix the duplicate rule 6 and the `refrencut/s` typo, render rule 8 wording.
- `hackathon.md`: schedule (Remotion spike first; editor is core), team split.
- `.env.example`: remove the real keys, drop `CAPTION_FONT`.
- `.gitignore`: add `library/`.
