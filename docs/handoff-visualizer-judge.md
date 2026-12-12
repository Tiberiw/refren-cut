# Handoff for Tibi: the judge scores visualizer reels unfairly (13 Dec)

**Done (13 Dec, merged into main):** steps 1 and 2. `_facts` sends `reel_kind` (`edit`, `overlay`, `collage`, `visualizer`) and `format`; `prompts/judge.md` scores each kind against its own goal (rule in `docs/editing-rules.md`, "Judge"). Step 3 (sort kinds separately) not done.

Branch: `visualizer-16x9` (not merged yet). Spec: `tasks/visualizer.md`.

## The problem

The judge (`services/api/judge.py`, prompt `services/api/prompts/judge.md`, your lane) scores every reel as a vertical, beat-cut footage edit. Visualizer reels are a different kind of video, so they always lose points for the very things the spec asks for:

| Job | Kind | Scores | What the judge said |
| --- | --- | --- | --- |
| `499c791d` | generated 16:9 visualizer (11 s of footage) | 6.0, 6.0, 4.5, 3.5 | "horizontal 16:9 instead of 9:16", "no cuts for 30 seconds", "static", "no footage" |
| `5de7d3eb` | 9:16 visualizer, no footage (older) | 6.8, 6.8, 6.8, 6.5 | "static background with zero cuts" |
| `feb32258` | slow collage (~30 s of footage) | 7.5, 7.5, 7.2, 6.8 | "same B-roll cycle repeats" (unavoidable with 5 clips) |
| `a5c3a86b` | normal edit + lyric overlay | 7.8, 7.5, 7.5, 7.5 | fine |

So in a mixed set the visualizers always sort last, and their reasons on the Results cards read like bugs.

## What reels the judge now sees

`Project.visual` tells you which kind a reel is (`services/api/models.py`, `Visual`):

| `visual` | Reel | Format | What "good" means |
| --- | --- | --- | --- |
| `None` | normal edit with karaoke captions (no longer made by the pipeline; still possible after edits) | 9:16 | as today |
| `mode = "overlay"` | normal beat-cut edit, moving lyrics on top (40 s+ of footage) | 9:16 | as today, plus lyric readability |
| `mode = "collage"` | slow collage of every clip, crossfades every 2 bars (20–40 s of footage) | 9:16 | smooth, even use of the clips, lyrics readable; few cuts and some repetition are by design |
| `mode = "visualizer"` | generated-image lyric visualizer (under 20 s of footage or none) | **16:9, 1920×1080** | lyric sync and progressive reveal, typography, the generated object fitting the song, readable text; no cuts and no footage are by design |

## What to change

1. Give the judge the reel kind. `_facts(project)` in `pipeline.py` already feeds facts to the prompt; add `visual.mode` and `visual.style` there.
2. In `prompts/judge.md`, score each kind against its own goal. Don't take points off a `visualizer` for being 16:9, having no cuts or having no footage, and don't take points off a `collage` for slow cuts.
3. Optional: sort visualizer reels separately from footage reels on Results, or show the kind on the card, so scores aren't compared across kinds.

Change the rule in `docs/editing-rules.md` first, then the prompt (CLAUDE.md, rule 7).

## Also on this branch (for context)

- Footage thresholds: under 20 s (or none): generated 16:9 visualizer with a New job warning; 20–40 s: slow collage (9:16); 40 s and over: normal edit with the lyric overlay.
- Generated images: Nano Banana (`GEMINI_IMAGE_MODEL`, default `gemini-3.1-flash-image`), exactly 1920×1080, cached per lyrics in `out/cache/symbol/`. Same `GEMINI_API_KEY`.
- `Project.width/height` now allow 1920×1080 (visualizer only), and `ClipView` has `width/height` for the cards.
