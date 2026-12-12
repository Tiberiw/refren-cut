# LLM prompt specs

What each Gemini prompt must do. The prompts themselves live in `services/api/prompts/*.md`, loaded at runtime (`string.Template`, `$var`). Every LLM call asks for JSON with a schema, retries once with the error, then falls back to code.

## Footage analyst (`prompts/footage.md`, video in)

**Output (JSON):** shots `{start, end, score 0–1, subject_x 0–1, tags[]}`.
- Split at visual cuts or clear scene changes.
- Score for energy, sharpness, light, artist visible.
- `subject_x` = horizontal centre of the main person (for the crop).
- Tags from: `artist_face`, `artist_full`, `crowd`, `stage`, `closeup`, `backstage`, `studio`, `vlog`, `selfie`, `dancing`, `wide`, `dark`, `blurry`.
- Footage is vlog, studio, behind the scenes, camera roll or concert; score for all of these, not only concerts.

If this call fails or is slow, skip it. The motion scan alone still gives decent shots.

## Planner (`prompts/planner.md`)

**Input:**
- Candidate moments: `47.21s | chorus | "Tonight we're dancing on the edge" | energy 0.8`
- Shot summary: counts per tag, best-scored shots
- The rules from `editing-rules.md`
- The user's clip length

**Output:** 4 plans, the JSON in `architecture.md`.

**Must:**
- Put `why` first, so the model reasons before choosing.
- Choose only from the given starts and tags.
- Clips 1–3 use the user's length; clip 4 picks the best section and its own length (20–50 s).
- Make clips differ in part and style; at most 3 clips on the same part.
- `reason` in English. `tiktok_caption` in the language the song is sung in; keep lyric quotes exactly as sung.
- Include one example answer in the prompt.

Code still validates everything: starts snap to candidates, lengths clamp, parts rebalance.

## Judge (`prompts/judge.md`)

**Input:** the rendered clip (Gemini watches the MP4) plus facts: hook in the first 2 s, cut count, caption coverage, part, length.
**Output:** `{score 0–10, reason}` with `reason` in English. Scores sort the Results. Re-planning clips below 6 is a nice to have.

## Effects (`prompts/effects.md`, nice to have)

**Input:** the clip's cut times, beat events with their type (kick, snare, vocal shout, drop, pre-chorus), the shots used, the style, the pack.
**Output (JSON):** list of `{t, type, duration, intensity}` using only effects from `editing-rules.md`.
**Must:** follow the Effects table and the hard rules; one hit per beat; never exceed the limits (code clamps anyway). Until this exists, code rules place effects.

## Debugging
- Every prompt and raw response is saved in `out/<job_id>/debug/`. Read them first when a pick looks wrong.
- Log each pick beside the facts: start, part, lyric line.
- Test set: 2 songs in `library/` with the best hook start marked by hand. Compare after prompt changes.
