# Design: generated 16:9 visualizer variants (13 Dec)

Replaces styles A–F for the **generated 16:9 visualizer** (under 20 s of footage, or none). Agreed with the user in conversation after reviewing job `499c791d`. The base rules are in `tasks/visualizer.md`: the 16:9 frame, the left lyric column, progressive reveal and wipe, the one lyric-derived object, and missing assets failing safely.

## Why

The user reviewed the first 16:9 visualizers. They liked:
- heavy rain, the vignette, and the rippled reflection (draft 1);
- the typography of drafts 2 and 3 (serif, condensed caps);
- the generated CD artwork (draft 4);
- the image drifting a little and glowing on the beat.

They disliked the static spheres (the rain beads) and the film reel. Instead of fixed styles, the visualizer becomes a **tree of choices** over one base.

## Base: in every variant

- **Object:** the generated scene image's object floats gently (a slow bob) and drifts a little. It glows on **downbeats** (a stronger pulse on bar 1, calm in between). It stands on a **reflective floor**: the object and the lyric column are both mirrored in it, with ripples.
- **Vignette:** soft dark edges around the whole frame.
- **Lyrics:**
  - the left column (8–58%) with progressive reveal, held blocks and the sideways blur-wipe;
  - each syllable or fragment appears with a **fast fade-in** (~0.12 s) and a **small travel** (a few pixels into place);
  - impact words take **one accent colour picked from the generated image**, one per draft.
- **Frame:** 1920×1080, 30 fps.

## Choices (the tree)

| Choice | Options |
| --- | --- |
| Typography | **serif** (lowercase editorial serif, off-white) · **caps** (bold condensed capitals, white) |
| Object | **colour** scene image · **mono** (black-and-white) scene image · **CD** jewel case with the generated artwork |
| Weather | **rain** · **dust** |
| Extras (each on/off) | **crimson** opening wash · **grain** (film grain) |

That's 2 × 3 × 2 = **12 looks**, × 4 for the extras = 48 variants.

### Rain: looking through wet glass

- Droplets on the glass act as small lenses: each shows a magnified, upside-down view of the scene behind it, with a highlight and a soft shadow. There's a faint mist over the frame.
- Now and then a big drop runs down the glass, picks up small drops on its way and leaves a short trail.
- Rain streaks fall behind the glass.
- Drops hit the reflective floor with small splashes and ripples.
- It's built with DOM/CSS/SVG only (no GPU shader), so renders stay about as fast as now. A refraction shader computed per pixel was ruled out: renders run without a GPU.

### Dust

- Clear glass, no rain.
- Fine dust particles fall slowly down the frame.
- Never rising particles, never static spheres.

### Removed

- The film reel (never used again).
- The cyan script impact words (old A) and the neon cycling (old E).
- The A–F style letters for the generated visualizer.

## Drafts

A job makes 4 drafts. They are spread automatically across the tree so they're as different as possible:
- both typographies;
- all three objects;
- both weathers;
- the extras alternating on and off.

There's no picker on the New job form for this yet. The editor's Visual tool lets each draft change its typography, object, weather and extras.

## Not in scope

- The 9:16 footage modes (collage for 20–40 s, overlay for 40 s and over) keep their current lyrics.
- The judge prompt (see `docs/handoff-visualizer-judge.md`, Tibi's lane).

## Data

`Visual` (Python and TS) gains `typography`, `object`, `weather`, `crimson`, `grain`, `accent` (the colour picked from the image) and `artwork`. `style` stays for the 9:16 footage modes. The accent colour is picked in Python from the generated image: its most vivid colour, lightened if it's too dark to read.
