# LLM prompt specs

What each prompt must do. Write the prompts themselves at the event, in `services/api/planner.py`.

## Footage analyst (Gemini, video in)

**Output (JSON):** shots `{start, end, score 0–1, subject_x 0–1, tags[]}`.
- Split at visual cuts or clear scene changes.
- Score for energy, sharpness, light, artist visible.
- `subject_x` = horizontal centre of the main person (for the crop).
- Tags from: `artist_face`, `artist_full`, `crowd`, `stage`, `closeup`, `backstage`, `studio`, `wide`, `dark`, `blurry`.

If this call fails or is slow, skip it. The motion scan alone still gives decent shots.

## Planner (Gemini)

**Input:**
- Candidate starts: `47.21s | chorus | "Tonight we're dancing on the edge" | energy 0.8`
- Shot summary: counts per tag, best-scored shots
- The rules from `editing-rules.md`
- Number of clips wanted

**Output:** the JSON in `architecture.md`.

**Must:**
- Put `why` first, so the model reasons before choosing.
- Choose only from the given starts and tags.
- Make clips differ in moment, length and style.
- Write natural Romanian (not translated English); keep English lyric lines as they are.
- Include one example answer in the prompt.

## Effects (`prompts/effects.md`)

**Input:** the clip's cut times, beat events with their type (kick, snare, vocal shout, drop, pre-chorus), the shots used, the style.
**Output (JSON):** list of `{t, effect, duration, intensity}` using only effects from `editing-rules.md`.
**Must:** follow the Effects table and the hard rules; one hit per beat; never exceed the limits (code clamps anyway).

## Judge (nice to have)

**Input:** a few frames of the rendered clip plus facts (hook in the first 2 s, cuts count, caption coverage).
**Output:** `{score 0–10, reason_ro, fix}`. Below 6 → re-plan that clip once.

## Debugging
- Every prompt and raw response is saved in `out/<job_id>/debug/`. Read them first when a pick looks wrong.
- Print each pick beside the facts: start, section, lyric line.
- Test set: 2 songs with the best hook start marked by hand. Compare after prompt changes.
