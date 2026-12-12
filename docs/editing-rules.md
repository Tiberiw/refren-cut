# Editing rules

What makes a music clip catchy, written as rules. The prompts in `services/api/prompts/` are built from this file, and code enforces the hard limits. Update this file when we learn something from real footage or from the label.

## Hook first
- The first second decides if people keep watching. Open on the hook line or the chorus downbeat, never on an intro or silence.
- The opening shot is the strongest visual we have: the artist's face, the biggest crowd moment, the most motion.

## Rhythm
- Cuts land on beats, always. Off-beat cuts feel amateur immediately.
- Verse: cut every 2 bars. Chorus: every bar. Build-up / last bar before a drop: every half bar.
- Never hold one shot longer than 2 bars. Never cut faster than 0.35 s.
- Vary rhythm between variants: calm (2 bars), normal (1 bar in chorus), hype (half bars in chorus).

## Footage
- Prefer: artist singing (mouth visible on the hook), crowd reacting, close-ups, movement.
- Avoid: dark, blurry or empty frames, logos of other brands, long static wide shots.
- No footage moment repeats inside one clip.
- Never two pieces of the same file back to back (they read as one long shot), and no file takes over a clip.
- Stay with the opening shot's kind (concert vs vlog/studio) when scores are close; don't alternate every cut.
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
| Snare / clap hits | Every 2nd and 4th beat, alternating between the two options | Scale punch-in to 110% **or** whip-pan blur | 0.2–0.4 s |
| Colour grade | Whole clip, applied last | One look per job (contrast, white balance, film grain) | — |

**Hard rules: do NOT**
- **No full-clip stacking.** Never run heavy effects (RGB split, shake, strobe) across a whole 15 s clip. Keep them to 3–6 frame bursts (0.1–0.2 s at 30 fps) right on audio transients, so faces and lip-sync stay readable.
- **No one-tap presets.** Every effect is keyframed: scale e.g. 100% → 112% easing back to 105%, rotation −2° → 0°. Keyframes look cleaner and avoid the generic template look viewers scroll past.
- **Colour grade last.** Apply one consistent grade to every clip after cutting and effects, matching contrast, white balance and grain, so footage from different places looks like one visual identity.
- **One hit per beat.** Never stack shake + punch-in + blur on the same beat.
- **Don't speed-ramp shots where the artist sings to camera.** Lip-sync breaks.

## Captions
- Word-by-word karaoke highlight, 2–4 words per line, timed to the vocals.
- Big, bold, high contrast, lower third, inside TikTok's safe area (not in the bottom ~15%, not under the right-side buttons).
- Correct Romanian letters (ă â î ș ț). English lines stay exactly as sung.
- No captions during instrumental parts. That's fine.

## Variants
- A job makes 4 clips. Clips 1–3 use the user's length (20–40 s); clip 4 is the AI's pick (20–50 s, the length follows the chosen section).
- Clips differ in part of the song (pre-chorus + chorus, chorus, hook, verse, bridge), style (calm/normal/hype), effect pack and colour look. At most 3 of the 4 clips use the same part.
- Effect packs: punch (zoom punches), flash (flashes and whips), cinematic (smooth, build-up zooms), minimal (few, subtle hits). Each pack has its own look. No effect is mandatory.
- A shot is never used twice in one clip; different clips may reuse the same shot.
- Fade-in / fade-out are chosen at random per clip and can be toggled in the editor.
- All numeric limits live in `shared/limits.json`; code clamps every value to them.