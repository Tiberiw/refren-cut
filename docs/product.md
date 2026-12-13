# Product

## What it does

A label marketer uploads one song, its lyrics and some footage (vlog, studio, behind the scenes, camera roll, concert). A few minutes later they get **4 vertical clips**, each 20–40 s (the AI's pick up to 50 s), ranked, with a one-line reason in English and a ready TikTok caption. Any clip can be opened in a CapCut-style editor where every AI decision can be changed, with instant preview.

Every clip:
- opens on the hook (usually a chorus start), never on a random moment
- uses a part of the song (pre-chorus + chorus, chorus, hook, a verse, bridge); at most 3 of the 4 clips use the same part
- cuts on the beat, faster in the chorus than in the verse
- uses the most energetic, best-framed footage, cropped to 9:16 around the subject
- shows karaoke captions that light up word by word with the singing, in whatever language the artist sings
- has its own effect pack and colour look, so the 4 clips look clearly different

## Why it matters (pitch)

Every release needs a steady stream of short videos, and labels sit on hours of footage nobody has time to cut. Generic clippers (Opus Clip, Vizard, Klap) are built for talking heads. Refrencut understands songs: chorus, beat, sung lyrics.

We never claim to predict views. The ranking is a scored, explained guess; the label posts several variants and keeps what performs. Refrencut makes variants cheap.

## Scope

**Must have, in priority order**
1. Polished clips end to end: upload, live progress, 4 clips with beat cuts, 9:16 crop, karaoke captions, effects and looks
2. Editor (see `editor.md`)
3. Effect packs and looks clearly different per clip
4. Judge scores and final ranking

**Nice to have**
- "Load demo" button that fills the New job form from `library/`
- Gemini effects pass (Gemini places effects; code still clamps them)
- Judge re-plans clips that score below 6

**Out of scope**
- Posting to TikTok, user accounts, payments, cancelling a job, several jobs at once
- Watermark / artist logo
- Mobile layout
- Generating any AI likeness of real people
- Downloading artist content from YouTube/Instagram

## Screens

Dark, minimal, modern, "artist" feel, built strictly on `web_video_editor_ui_color_system.md`. UI text is in English. Sketches are in the design spec.

**1. New job**
- Song (`.wav`/`.mp3`), lyrics (paste or `.txt`), footage (`.mp4`, one or many): drag and drop or browse
- Clip length slider, 20–40 s (default 30)
- Caption font (from the pool) and colours, with live 9:16 preview (see `caption-style.md`)
- Generate (the one gradient button). Locked while a job runs.

**2. Generating**
- Step bar: Analysing song → Timing lyrics → Watching footage → Planning clips → Rendering → Judging
- Animated song waveform with sections and beats appearing as they're found
- Plain-English live log ("Chorus found at 0:47", "Splitting concert.mp4 into 23 shots")
- Shot thumbnails as footage is scored; clip cards as each clip finishes

**3. Results**
- 4 cards in arrival order, sorted by judge score once all are done
- Each card: player, rank + score, song part + length, English reason, TikTok caption with copy button, Edit, Download (one MP4), Make another version
- The clip whose length the planner chose is marked with a yellow "AI's pick · 42s" pill
- "Make another version" adds a card right after the original, labelled "variant of #N"
- **Chat** (right column, once all clips are done): the author asks for changes in plain words ("make #2 calmer", "no flashes", "swap the shot at 0:05 for a crowd shot") to one clip or all of them. The AI applies them as a new version of each clip (re-rendered), shows what changed as chips with Undo, and says plainly what it can't do. Pausing a clip lets "here" point at that moment. Spec: `docs/superpowers/specs/2026-12-13-clip-chat-design.md`

**4. Editor** — see `editor.md`.

## Demo materials

- Best: Global Records song + lyrics + footage (ask on site)
- Backup: Suno-generated song with our own lyrics + Pexels stock footage (licensed for free use)
- Development: whatever is in `library/`
