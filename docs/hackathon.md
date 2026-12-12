# Hackathon playbook

## Rules that affect us
- **No code before the event (Art. 5.2).** Ideas, designs, research and docs are allowed; product code is not. Breaking it can mean disqualification even after winning (3.6).
- **Build only in event hours (5.1).** Day 1 roughly 10:00–22:00, day 2 about one hour before hand-in. Laptops can't stay overnight (12.5). No coding at home unless organisers say yes in writing.
- **Walk-by cut (5.6).** Jurors walk around during the build and pick at most 11 teams for the final demo. Have something visibly working early, someone always at the table, and a 30-second explanation ready.
- **Scoring.** Impact 30, Functionality 25, Originality 20, Applicability 15, Presentation 10. Below 2.5/4 average = no prize (7.7).
- **Demo:** 4 minutes + 3 minutes questions.
- **€1,000 buy option (8.4).** The organiser can buy full rights to any project within 12 months.
- **Content.** No AI likeness of real people without written consent. No scraped copyrighted content. Declare public datasets.
  - *Update 12 Dec, ~18:00 (reported by the team, not yet in writing from the organisers):* the organisers relaxed the scraped-content rule. Get it in writing before the demo. Footage owners' copyright and site terms (e.g. Pinterest) still apply; for the demo, prefer free-licence stock (Pexels, Pixabay, Mixkit) and record sources in `library/footage/SOURCES.md`.
- **Declare in the submission** that docs and Claude Code setup were prepared before the event.

## Lanes (team split)

Work runs in 3 Claude Code sessions, one per lane; each lane only edits the files it owns. Full ownership table and dependencies: "Parallel sessions (lanes)" in `docs/superpowers/plans/2026-12-12-refrencut.md`.

| Lane | Who | Owns |
| --- | --- | --- |
| A. API and brains | Tibi | FastAPI, jobs, shared contracts, Gemini client, planner, lyrics + word timing, footage analysis, pipeline wiring, judge, editor save/actions/variants, pitch |
| B. Media and video | Media engineer | ffmpeg prep, allin1 + markers, building `project.json` (cuts, shots, packs, looks, captions), Remotion composition, render service |
| C. Frontend | Whoever is free first | Design system components, New job, Generating, Results, Editor, deck, backup video |

Blocked for more than 30 minutes? Say it, and change the plan.

## Schedule (day 1)

| Time | Goal |
| --- | --- |
| 10:00–10:45 | Lane A: repo + shared contracts (`shared/limits.json`, `models.py`, `types.ts`). Lane B: Remotion render speed test. Lane C: design-system components. Ask Global Records for songs, lyrics, footage |
| 10:45–13:00 | Each part works alone with fakes: analysis, planner, `build_project`, composition, render service, screens on a fake job |
| 13:00 | **First end-to-end run, however ugly.** From now on `main` always works (walk-bys) |
| 13:00–17:00 | Judge, editor actions and save, editor screen, real API in the UI |
| 17:00–19:00 | Quality pass on real footage: packs, looks, crop, caption look; editor tools in priority order |
| 19:00–21:00 | Load demo (nice to have), golden run on the demo song, backup screen recording, deck, rehearse twice |
| 21:00 | Code freeze |

## Where to focus
1. **End-to-end early.** A full ugly run at 13:00 is worth more than a perfect module at 18:00.
2. **Timing correctness.** Cuts on beats, captions in sync. This is what a music label notices first.
3. **Footage choice and crop.** Good shots of the artist make or break the clip.
4. **Romanian captions.** Correct letters and sync. Everyone in the room reads Romanian.
5. **Demo reliability.** Golden run ready, backup video recorded, phone hotspot tested.

## Risks and fallbacks

| Risk | Fallback |
| --- | --- |
| Venue wifi slow or down | Phone hotspot; footage pre-loaded; golden run; backup video |
| Replicate slow or down | librosa beats + chorus from repeated lyrics |
| Alignment drifts | Audio Isolation first; else line-level captions per section |
| LLM returns bad JSON | Retry once with the error; else rule-based plan |
| No footage from the label | Pexels stock footage or footage we film |
| Live render too slow | Start the job at the start of the pitch, reveal at the end |
| "Isn't this just Opus Clip?" | Show beat-locked cuts + sung-lyric karaoke next to a plain auto-clip |

## Demo script (4 min)
1. **0:00:** upload the song, press Generate, then start talking.
2. **0:20:** the problem: every release needs dozens of short videos; hours of footage, nobody to cut it.
3. **1:00:** job screen: chorus on the waveform, shots scored, plans appearing.
4. **1:45:** results: play #1 full screen with sound, then #2, read its reason.
5. **2:45:** the proof: time and cost per clip vs an editor.
6. **3:15:** what's next: post the variants, learn from views, feed it back into ranking; later, send each clip to the right fans.

**Likely questions:** how is it different from Opus Clip (understands songs); can you prove the ranking (not yet, it's a scored guess, the feedback loop is next); who owns the output (the label, we only re-cut their material); cost per song (the measured number from the golden run).
