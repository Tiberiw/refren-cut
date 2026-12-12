# Handoff for Tibi's Claude: camera-roll editing (12 Dec, ~17:45)

Read `CLAUDE.md` and `docs/handoff-mvp.md` first. This covers what changed since `7e593a5` (the MVP handoff), all on `main`.

## What the label asked for, and where it lives

The user (label side) reviewed real clips and changed the editing style. The rules are in `docs/editing-rules.md` (Rhythm, Footage and Effects sections). Code is in `services/api/project.py` and `packs.py`.

- **Camera roll, not an artist edit.** People get no priority. The planner's `prefer_tags` are no longer used for shot choice. The next shot is ranked by: colour match with the previous shot's last frame, then tags not shown yet, then Gemini score, plus a seeded per-file bias.
- **Every file once** before any file repeats. Repeats add up to at most 2 s per reel (`REPEAT_MAX_S`). A repeated file takes the piece furthest from its used pieces (a "time skip").
- **Colour match** uses `analysis/media.color_samples` (ffmpeg keyframe Y/U/V, 8-bit). Results are cached in `out/cache/colors/`. `build_project` loads them itself from `data/<job>/footage`, so the pipeline didn't change.
- **Rhythm:** one cut per bar in every style. Every other bar is a **double cut**: cuts on beats 3 and 4 too (shots of 2, 1, 1 beats). See `cut_plan()`.
- **Effects:**
  - No punch-in "bounce" (every pack has `punch=0`).
  - The double bars carry the effects: a shake on the beat-3 cut and a transition on the beat-4 cut.
    - punch: zoom
    - flash: flash and whip, alternating
    - cinematic: a zoom every other double bar
    - minimal: none
  - At most one effect per beat.
- **Clips differ:** the opener rotates through the 5 best shots by seed, and each clip leans on its own files.
- **Styles** (calm/normal/hype) now cut at the same speed. Clips differ in moment, footage, pack and look.

On the Si scuze job, a 30 s clip is 37 shots from about 35 different files, with 0–2 s recycled and small colour jumps.

## Other fixes on main

- `f41262f` **editor:** the Player played black video. `ShotLayer` used `layout="none"`, which turns off Remotion's premounting. It now uses `shotSequence()`. The ruler no longer selects text while scrubbing.
- `a6da45b` / `1e6c984` **render:** on a phone hotspot, WSL resets the network interface about once a minute. Chrome then drops in-flight requests, even to localhost (`net::ERR_NETWORK_CHANGED`), which failed one clip per job.
  - The composition now puts the network-change marker back on the error, so Remotion retries just that frame.
  - The render service also retries a whole render once.
  - `render.py` `TIMEOUT` is now 720 s.
  - The frame-retry path hasn't fired in a live run yet: no network change happened since.

## Judge scores (same song)

- Before the changes: 7.3 / 7.2 / 7.5 / failed.
- Camera roll, one cut per bar: 8.5 / 8.5 / 7.5.
- With double cuts: 7.5 on all four.

The judge praises the beat sync and marks down a "random, disjointed montage". Its prompt (`prompts/judge.md`, your lane) grades an artist-brand clip, not this style. Consider updating it to match `editing-rules.md`.

## Open

- **The user's request for "a feature for transitions" is not done.** I asked what they mean and haven't heard back. The options were: new transition types (needs new values in the `Transition` type in `models.py` / `types.ts`), a control for how many transitions, or transitions on musical moments.
- **Footage:** the demo footage is now 41 files. See `docs/library-removed.md` for the 12 to delete on your laptop.
- **`refrencut-cache.zip` was NOT repacked.** It still holds the old cache with 53 files. That still works: unpack only adds missing entries, and unused ones are ignored.
- **Editor server actions (handoff-mvp item 2):** Save is verified (it writes `project.v1.json`, and the card goes "updating" → "ready"). Move moment, length, style, reset and "another version" are untested.
- **Footage tags:** Gemini's tags have no nature or animal categories, so "show something new" can't tell a panda from the sky.
- **Tests:** 239 Python tests and 123 TS tests pass.
