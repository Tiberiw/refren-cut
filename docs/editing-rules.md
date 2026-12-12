# Editing rules

What makes a music clip catchy, written as rules. The prompts in `services/api/prompts/` are built from this file, and code enforces the hard limits. Update this file when we learn something from real footage or from the label.

## Hook first
- The first second decides if people keep watching. Open on the hook line or the chorus downbeat, never on an intro or silence.
- The opening shot is the strongest visual we have (best-scored shot), whatever is in it.

## Rhythm
- Cuts land on beats, always. Off-beat cuts feel amateur immediately.
- Cuts follow the music's small events: **sung syllables and hi-hats**, quantised to the 8th-note grid (half beats), so they stay on the rhythm. Downbeats count too. Fast pace: about 0.6 s per shot in the chorus, 0.8 s elsewhere. **Never shorter than 0.30 s** (label feedback, 12 Dec).
- Variants differ in moment, footage, pack and look, not in cut speed.

## Footage
- The clip is a **camera roll**: everything that happened recently, cut to the beat. Shots with people have the same priority as everything else (sky, animals, places, food…). Show as many different things as possible.
- Avoid: dark, blurry or empty frames, logos of other brands.
- Every file is used once before any file is used again. Repeats add up to **at most 2 s per reel**.
- A repeated file takes a piece far from the pieces already used (start, middle, end: the illusion of a time skip). No footage moment repeats.
- Never two pieces of the same file back to back.
- Short themed runs: 2–3 related shots in a row (concert, nature, night, animals…) read as a story; never a long run of one theme. Judge feedback: a random jump every cut feels disjointed.
- Colour match: the next shot starts with colours close to the ones the previous shot ends with; if that's too hard, at least avoid harsh jumps.
- Crop to 9:16 around the subject. If no subject is found, centre crop; blurred-background fill as last resort.

## Effects

This section is the source for the effects prompt (`services/api/prompts/effects.md`). The LLM decides **where** effects go, using the cut times and beat events code gives it. Code renders them as keyframes and clamps every value to the limits below. Change a rule here first, then in the prompt.

**What the triggers mean in our data**
- Kick drum = beats 1 and 3 of a bar (allin1 beat positions)
- Snare / clap = beats 2 and 4
- Vocal shout = a sharp loudness peak in the isolated vocals
- Drop = first downbeat of a chorus, or a sharp jump in song loudness
- Pre-chorus = the section right before a chorus (allin1 label, or the last 2–4 s before a chorus)

**Effects and when to use them**

| Effect | Trigger | Values | Duration |
| --- | --- | --- | --- |
| Vignette | Whole clip, subtle; stronger during the pre-chorus build | Edges darker, never obvious | — |
| Shake (vertical or rotational, high-frequency, low-amplitude) | Strictly on kick drums or vocal shouts | Small movement, rotation within ±2° | 0.15–0.25 s |
| Speed ramp | Long footage shots only | Up to 200%, never above | Per shot |
| Directional blur | Rapid whip-pans, zoom-ins, speed-ramped segments | Blends harsh cuts into kinetic movement and masks frame-rate stutter | During the movement |
| Warm halo | Around bright light sources (streetlamps, glare, rim light) | Soft and warm; deep shadows stay dark | Whole shot |
| Pre-chorus build | The 2–4 s before the chorus | Gradual zoom-in 100% → 115% plus vignette | 2.0–4.0 s |
| Snare / clap hits | Rarely: at most once every 4 bars, and only in the flash pack | Flash **or** whip-pan blur. No punch-in "bounce" | 0.2–0.4 s |
| Colour grade | Whole clip, applied last | One look per job (contrast, white balance, film grain) | — |

**Hard rules: do NOT**
- **No full-clip stacking.** Never run heavy effects (RGB split, shake, strobe) across a whole 15 s clip. Keep them to 3–6 frame bursts (0.1–0.2 s at 30 fps) right on audio transients, so faces and lip-sync stay readable.
- **No one-tap presets.** Every effect is keyframed: scale e.g. 100% → 112% easing back to 105%, rotation −2° → 0°. Keyframes look cleaner and avoid the generic template look viewers scroll past.
- **Colour grade last.** Apply one consistent grade to every clip after cutting and effects, matching contrast, white balance and grain, so footage from different places looks like one visual identity.
- **One hit per beat.** Never stack shake + punch-in + blur on the same beat.
- **Don't speed-ramp shots where the artist sings to camera.** Lip-sync breaks.

## Trends (TikTok benchmark)
- When a job has a TikTok benchmark (`services/api/benchmark.py`), the planner and the judge get a trend brief: what the top 20% of current TikToks in the genre and country do differently from the bottom 20%, ranked by (shares + saves) / views, with both numbers.
- **Clips 1–3 keep our rules.** The AI's pick becomes **two TikTok trend versions (clips 4–5)**: cut at the winners' pace (one cut every 1 / winners' cuts-per-second, 0.6–4 s) **still on beats**, at the winners' length (20–50 s), opening on a chorus or hook. Everything else (footage, packs, captions) follows the rules above.
- Scores are quality only. Following the trend never raises or lowers a score; a trend version gets a "matches N/4 winning patterns" tag instead.
- Trend versions only for the normal beat-cut edit (40 s of footage or more). With less footage (slow collage or 16:9 visualizer) the job makes 4 clips; the trend panel still shows.
- No benchmark, or it failed: 4 clips, these rules alone, exactly as before.

## Judge: each kind of reel against its own goal
- **Edit / overlay** (40 s of footage or more, 9:16): hook in the first 2 s, cuts on the beat, synced captions, good footage (overlay: also readable lyrics).
- **Collage** (20–40 s of footage, 9:16): smooth, even use of the clips, readable synced lyrics. Few cuts and some repetition are by design.
- **Visualizer** (under 20 s of footage, 16:9): lyric sync and progressive reveal, typography, the generated image fitting the song, readable text. 16:9, no cuts and no footage are by design.
- Code tells the judge the kind (`reel_kind`, `format`); the judge never takes points off a kind for what it is made to be.

## Captions
- Word-by-word karaoke highlight, **4–6 words per line**, timed to the vocals. Mixed sizes: the longest word of each line big in the caption font, the others small in a lighter font (Poppins Medium).
- Big, bold, high contrast, lower third, inside TikTok's safe area (not in the bottom ~15%, not under the right-side buttons).
- Correct Romanian letters (ă â î ș ț). English lines stay exactly as sung.
- No captions during instrumental parts. That's fine.

## Variants
- A job makes 4 clips. Clips 1–3 use the user's length (20–40 s); clip 4 is the AI's pick (20–50 s, the length follows the chosen section).
- **A length is a maximum, never exceeded** (sections differ in length). The clip ends on the last downbeat before it, or where a section ends in the last 8 s before it; never shorter than 20 s.
- Clips differ in part of the song (pre-chorus + chorus, chorus, hook, verse, bridge), style (calm/normal/hype), effect pack and colour look. At most 3 of the 4 clips use the same part.
- A **transition on every other cut that lands on a downbeat**; a **shake on a cut that lands on a sung syllable**, at most once per bar. Other cuts stay straight.
- Effect packs: punch (zoom transitions, shake, build-up zoom), flash (flash and whip transitions alternating, shake, rare snare hit), cinematic (a zoom on every other double bar, no shake, build-up zoom), minimal (straight cuts). Each pack has its own look. **Don't overuse effects**: no punch-in bounce on cuts, at most one effect or transition per beat. No effect is mandatory.
- A shot is never used twice in one clip; different clips may reuse the same shot.
- Fade-in / fade-out are chosen at random per clip and can be toggled in the editor.
- All numeric limits live in `shared/limits.json`; code clamps every value to them.