# Product

## What it does

A label marketer uploads one song, its lyrics and a folder of long footage (concert, studio, behind the scenes). About five minutes later they get 6–8 vertical clips, 15 or 30 seconds each, ranked, with a one-line reason in Romanian and a ready TikTok caption for each.

Every clip:
- opens on the hook (usually a chorus start), never on a random moment
- cuts on the beat, faster in the chorus than in the verse
- uses the most energetic, best-framed footage, cropped to 9:16 around the subject
- shows karaoke captions that light up word by word with the singing, in Romanian and English

## Why it matters (pitch)

Every release needs a steady stream of short videos, and labels sit on hours of footage nobody has time to cut. Generic clippers (Opus Clip, Vizard, Klap) are built for talking heads. Refrencut understands songs: chorus, beat, sung lyrics.

We never claim to predict views. The ranking is a scored, explained guess; the label posts several variants and keeps what performs. Refrencut makes variants cheap.

## Scope

**Must have (by ~19:00)**
1. Upload song + lyrics + footage, start a job
2. Live progress per pipeline step
3. 6–8 rendered clips with beat cuts, 9:16 crop and karaoke captions
4. Ranked grid with reason + TikTok caption + download

**Nice to have (only if must-haves are solid by 19:00)**
- Artist style preset (font, colours, logo watermark)
- "Make another version" button per clip
- Show the plan behind a clip (moment, style, why)
- Editor panel per clip (see `editor.md`, "Today's editor panel")

**Out of scope**
- Posting to TikTok, user accounts, payments
- Generating any AI likeness of real people
- Downloading artist content from YouTube/Instagram

## UI (subject to change)

Three screens. Keep them simple and dark, with the video as the hero.

**1. New job**
- Song upload (MP3/WAV)
- Lyrics box (paste text)
- Footage upload or pick from library (already uploaded files)
- Number of clips (default 6), clip length (15 / 30)
- Caption font (from the pool) and colours, with live preview (see `caption-style.md`)
- Generate button

**2. Job running**
- Step timeline: Analysing song → Timing lyrics → Watching footage → Planning clips → Rendering → Judging
- Waveform of the song with the detected chorus highlighted (this looks great on stage)
- Short live log of agent decisions in plain words ("Chorus found at 0:47", "32 shots scored", "Plan 3: hype cut, last chorus")

**3. Results**
- Grid of 9:16 players, ranked #1 first
- Under each: score, one-line reason (Romanian), TikTok caption with copy button, download button
- Optional drawer: the clip's plan (moment, style, why)
- **Edit** button per clip, opens the editor panel

## Demo materials

- Best: Global Records song + lyrics + footage (ask on site, first thing)
- Backup: Suno-generated song with our own lyrics + Pexels stock footage (licensed for free use)
