<!--
Implementation brief for Claude Code.
This task adds a music visualizer mode to Refrencut.
-->

# Task: Music lyric visualizer

## Objective

Build a synchronized, visually energetic music lyric visualizer mode for Refrencut that reads like a finished music-video visual rather than a static caption overlay. It combines progressive lyric motion, high-contrast editorial typography, beat-synchronized effects, subtle raindrop motion, and lyric-driven symbolic visual elements.

---

## Core Invariants

- **Generated frame and aspect ratio:** Every generated visualizer scene and image must use a strict 16:9 landscape aspect ratio at 1920x1080 and 30 fps. Never use 3840x2160, 9:16, 1:1, portrait, or square dimensions for generated visualizer assets or scenes. Do not letterbox or compose portrait or square artwork into a 16:9 scene.
- **Existing Refrencut vertical behavior:** Standard Refrencut clip exports and existing vertical 1080x1920 workflows remain unchanged unless explicitly operating in generated 16:9 visualizer mode.
- **Lyric fidelity:** Never translate, paraphrase, or alter supplied lyrics. Preserve original capitalization, hyphenation (for example, `Făt-Frumos`), and Romanian diacritics (`ă`, `â`, `î`, `ș`, `ț`).
- **One symbolic subject and subdued look:** When a lyric-derived symbolic visual element is used, select one unified object or one seamless hybrid object derived from the song's core theme or conflict. Keep saturation restrained, lighting soft and ambient, and backgrounds dark so the object never overpowers or clutters the lyrics.

---

## 16:9 Spatial Layout and Placement

- **Left / left-center lyric zone:** Approximately 8%-58% width. This is the dedicated column for titles and stacked lyric phrases over a dark, softly blurred, or textured backing.
- **Symbolic object zone:**
  - `Beside` is the default for 16:9. Place the single symbolic object on the right, approximately 60%-95% width and vertically centered, with clear negative space and zero overlap with the left lyric column.
  - `Behind`: Place the object near the frame center with lowered contrast and opacity so text passing over or near it stays clearly readable.
- **Bottom safe area:** Reserve the bottom approximately 15% of the frame for UI controls and breathing room.
- **Responsive preview:** Adapt only internal layout proportions to the viewport while keeping underlying asset and scene geometry at 1920x1080. Preview and MP4 render output must match.

---

## Style Presets

Provide six selectable visualizer presets. Each style adapts its visual language to the strict 1920x1080 16:9 generated scene.

### Style A - Rain-Glass Neon and Ripple Reflection

- Dark black base with foreground water droplets and condensation.
- Do not add a sharp floor seam or a flat reflection plane at approximately 75% height.
- If a reflection band is used, keep it below the lyric/object composition and feather it with a vertical mask toward transparent darkness.
- Reflection opacity must remain approximately 0.12-0.18; distortion must be soft and irregular, not a rigid mirrored duplicate.
- Do not create vector rings, bubbles, uniform spheres, or rigid 1px rain streaks.
- Mix heavy all-caps display, stencil, or distressed white text with electric cyan/blue `#38B6FF` script and highlights.
- Use rhythmic clusters of 2-4 lyric lines.
- Add soft neon glow without reducing text contrast or readability.

### Style B - Vintage Film Reel and Starfield

- Use a dark background with subtle floating dust and star particles.
- Place classic editorial serif lyrics in off-white `#F2F2F2` in short 1-4 word sequential cuts or fades on the left/center-left, approximately 5%-62% width.
- Pair the text with a distressed monochrome or sepia film reel and torn celluloid strip on the right, approximately 62%-98% width.
- Keep particles and film texture restrained.

### Style C - Monochrome Subway Portrait and Motion Blur

- Use a high-contrast black-and-white visual of a person with long hair inside a graffiti-marked subway car.
- Keep the subject framed within the right-side or masked scene; do not change the output to 9:16.
- Place bold, all-caps, condensed sans-serif white lyrics across the left/middle-lower region, approximately 45%-75% height.
- Switch lyric phrases rapidly on vocal beats.
- Add directional or radial motion-blur streaks and controlled black-and-white film grain.
- Keep grain and blur from obscuring the text.

### Style D - Jewel-Case CD and Editorial Serif

- Use a black background split into left editorial serif lyrics at approximately 8%-58% width.
- Place a right-side clear plastic CD jewel case at approximately 62%-96% width.
- Include realistic glass edges and reflections plus `Nota de Plata` artwork.
- Open with a crimson/red wash or tint, then settle into crisp white serif lines.
- Show short sequential lyric lines on the left.

### Style E - Multi-Color Neon Kinetic Typography

- Use a near-black textured background in `#070709` with faint floating specks.
- Use bold rounded typography with punchy kinetic movement.
- Dynamically use white, magenta, cyan, hot pink, lime green, yellow, and orange.
- Match colored glow halos to lyric emphasis or beats.
- Keep movement energetic but readable.

### Style F - Reference Pending

- No visual specification has been provided yet.
- Do not invent a look or alias Style F to Styles A-E.
- Keep Style F visibly disabled and labeled `Reference pending`.
- Once specified, retain the strict 16:9 frame.

---

## Typography, Progressive Reveal, and Motion

### Editorial Serif Default

- Use a high-contrast serif with tall slender strokes, delicate serifs, and a soft diffused off-white or pale-silver glow unless a style specifies a dedicated emphasis typeface.
- Main lyrics are left-aligned in compact 2-4 line phrase blocks.
- Main lyrics use lowercase editorial serif.

### Hierarchy

- **Title block:** Stack a tall, condensed uppercase serif title above a smaller, wider-tracked lowercase serif artist or subtitle credit.
- **Main lyrics:** Keep text left-aligned in the left lyric column.
- **Ad-libs:** Render smaller, lower-contrast parenthetical lowercase serif text such as `(cupidon, cupidon)`.
- Place ad-libs near the bottom-center during intro or accent beats before the main left-column buildup begins.

### Progressive Syllable and Word Reveal

- Reveal text in sync with vocal timing.
- Use short words, initial letters, partial syllables, or sub-word fragments that complete in place.
- Never use an instant full-line pop-in for the main lyric.
- Keep earlier words and lines anchored while later elements append.
- Avoid continuous layout jitter.
- Preserve word boundaries and supplied hyphenation.

### Phrase Clearing

- Hold a completed 2-4 line phrase briefly so it remains readable.
- Clear it with a fast horizontal motion-blur or wipe sweep.
- Prefer a sideways sweep over vertical exits or bouncing exits.
- Optionally carry a short lead-in fragment into the next phrase.
- Start the next phrase after the previous block has cleared sufficiently.

### Beat Effects and Raindrops

- Trigger concise beat transients.
- Use one primary effect per beat.
- Never combine shake, flash, punch, and strobe on the same beat.
- Render foreground raindrop streaks subtly enough that they do not obscure text.

### Symbolic Object Motion

- Use only slow, subtle ambient motion.
- Allowed motion includes gentle sway, slow rotation or ticking, light drift, and slight parallax.
- Do not use high-frequency shake or beat strobing on the object.
- Avoid frozen presentation. Prefer a `1.0 -> 1.03` scale breath or `+/-2px` vertical drift over 8-10 seconds.
- Reduce specular highlights and visual weight. The object should remain subordinate to the lyric typography.

---

## Visual Remediation and Refinement Standard

Treat this section as a quality gate for every generated visualizer scene. These refinements correct common synthetic artifacts and take precedence over purely decorative effects.

### Background and Surface Depth

- Remove sharp horizontal divider lines, hard horizon planes, and abrupt 75% height floor seams.
- Use a continuous charcoal atmospheric gradient, approximately `#07080A` to `#121419`, with soft bottom vignette.
- Do not clip or mirror the symbolic object across a flat floor.
- If reflections remain enabled, they must be vertically feathered and dissolve naturally into darkness.
- Use a mask equivalent to `linear-gradient(to bottom, rgba(0,0,0,0.18), transparent)` with final reflection opacity between `0.12` and `0.18`.

### Rain, Particles, and Film Texture

- Do not use procedural SVG or Canvas circles, bubbles, flat oval rings, uniform spheres, or rigid 1px rain streaks.
- Prefer fine monochrome film grain, subtle vertical scratches, sparse dust, and out-of-focus drifting bokeh.
- Keep atmospheric particles at approximately 10%-20% opacity.
- Organic texture must remain secondary to lyric text and the symbolic object.
- Never allow rain or particles to form a geometric visual pattern across the lower frame.

### Symbolic Object Cleanup

- Replace multi-item containers or cluttered groups with exactly one unified lyric-derived object.
- Do not combine unrelated props such as flowers, scrolls, notes, and jewelry in the same glass container unless they form a seamless hybrid whose combined meaning comes directly from the lyrics.
- Dampen bright rim lights, harsh specular highlights, and pastel saturation.
- A safe starting grade is `brightness(0.82)` and `contrast(1.05)`; retain enough detail for the object to read.
- Feather object edges into the dark background rather than placing a visibly cut-out asset over a flat floor.
- Do not show a static object as the default. Apply only slow ambient motion.

### Typography Cleanup

- Replace heavy or excessively wide serif faces with a tall, slender, high-contrast editorial serif.
- Preferred candidates are Cormorant Garamond, Bodoni Moda, or Playfair Display Regular/Medium.
- Use slight positive letter-spacing and clean vertical proportions.
- Main lyrics remain lowercase and left-aligned in the left column.
- Reserve condensed uppercase text for title cards.
- Use uniform off-white or pale-silver text near `#F2F2F2`.
- Apply only a soft pale-silver glow such as `text-shadow: 0 0 14px rgba(235, 240, 255, 0.25)`.
- Remove arbitrary tan, amber, gold, or other warm word colors.
- Scale or opacity may emphasize at most one emotional peak word per phrase.

### Semantic Phrase and Exit Cleanup

- Group lyrics by complete grammatical and emotional clauses.
- Never clear a phrase while it still contains a required final word or a meaningful clause.
- Use 2-4 compact lines per block whenever the lyrics support that grouping.
- Do not allow an orphan word to remain after a block clear.
- Hold the complete block briefly before exit.
- Replace in-place blur dissolution with a crisp horizontal phrase sweep:
  - Duration: 200-300ms
  - Motion: approximately `translateX(-40px)`
  - Effect: horizontal directional motion blur plus opacity fade
  - Easing: ease-in
- Preserve anchored words and lines during incremental entry and avoid reflow during entry.

---

## Lyric-Derived Symbolic Object Selection

1. Analyze the full lyrics for central themes, emotional conflict, relationships, or recurring imagery.
2. Choose one unified object or one seamless hybrid object that represents the meaning.
3. Do not default to generic music clichés or unrelated decorative props.
4. Record this metadata before generation:
   - `Chosen symbol: <object>.`
   - `<One sentence explaining how the object maps to the lyric themes.>`
5. If lyrics are missing, disable symbol generation rather than guessing.
6. If assets or references are missing, degrade gracefully using built-in primitives or fallbacks without crashing or inventing unprovided files.

---

## Footage Modes

### No Footage

- Render on a dark or textured background.
- Add progressive lyrics, beat accents, subtle raindrops, and optional supplied transparent PNG/WebP objects.
- Respect alpha channels and source aspect ratios without stretching or rectangular seams.

### Less Than 50 Seconds of Combined Footage

- Build a slow-motion collage across all available clips.
- Never reduce clip speed below 0.5x.
- Distribute usage evenly and use smooth transitions.
- Overlay visualizer typography and beat effects.

### 50 Seconds or More of Combined Footage

- Use existing Refrencut shot-selection and beat-cutting behavior.
- Apply the lyric visualizer treatment as an overlay.

---

## Architecture and Acceptance Criteria

### Integration

- Reuse existing `Project`, beat markers, caption styles, and Remotion composition architecture.
- Keep lyric reveal, beat effects, raindrops, and asset/object placement modular.
- Allow independent tuning of each module.
- Use only approved design-system tokens for UI controls.
- Keep Export as the sole gradient CTA.
- Keep existing 1080x1920 Refrencut outputs unchanged outside generated 16:9 visualizer mode.

### Acceptance Criteria

- Six style presets are selectable, with Style F disabled and marked pending until specified.
- Styles A-E match their defined treatments inside strict 1920x1080 16:9 scenes.
- No hard floor seam or sharp reflection cutoff is visible.
- Atmospheric rain does not use procedural rings, bubbles, spheres, or rigid lines.
- The symbolic object is one unified subject with subdued highlights and slow ambient motion.
- Typography uses a slender high-contrast editorial serif in a cohesive off-white/pale-silver palette.
- No random tan, amber, or gold word highlighting is applied.
- Progressive word, syllable, and fragment reveal works without text collisions.
- Phrase blocks remain semantically complete and hold before clearing.
- Phrase exits use a 200-300ms horizontal motion-blur sweep rather than an in-place blur dissolve.
- Completed 2-4 line phrase blocks clear with horizontal motion-blur or wipe transitions.
- Ad-libs and title hierarchy appear at the specified positions.
- A lyric-derived single symbolic object is selected with metadata mapping.
- The object uses subdued styling and correct `Beside` or `Behind` placement.
- Missing assets and missing lyrics fail safely.
- Footage modes below and above 50 seconds work reliably.
- Editor preview and rendered MP4 output match at 30 fps.
- Romanian diacritics remain correct.

### Verification Checklist

1. Render with no uploaded footage.
2. Render with one short MP4 clip.
3. Render with multiple clips totaling less than 50 seconds.
4. Render with multiple clips totaling at least 50 seconds.
5. Test mixed Romanian and English lyrics.
6. Verify Romanian letters `ă`, `â`, `î`, `ș`, `ț`.
7. Test missing transparent assets.
8. Test missing word timing data.
9. Test missing lyrics and verify no symbol is invented.
10. Test both `Beside` and `Behind` placements at 16:9.
11. Compare the editor preview with the final rendered MP4.
12. Inspect the completed scene for hard floor seams, clipped reflections, procedural rings, bubbles, and rigid rain lines.
13. Verify the symbolic subject is one unified object and remains visually subordinate to the lyrics.
14. Verify no mid-clause or mid-thought phrase clearing occurs.
15. Verify phrase exits last 200-300ms and use horizontal motion blur rather than an in-place dissolve.

---

## Ready-to-Paste Prompt for Another LLM

```text
Create a 16:9 widescreen (1920x1080) lyric visualizer specification and single-object visual prompt following these exact rules:

1. STRICT 16:9 FRAME AND ZONES
- Output MUST be 16:9 landscape (1920x1080).
- Never use 3840x2160, 9:16, 1:1, portrait, or square framing.
- Keep lyric typography in the left/left-center zone (approximately 8%-58% width) over a dark, softly blurred, or textured background.
- Keep one symbolic visual object in the right zone (approximately 62%-95% width, vertically centered) with clean separation for "Beside", or centered at lowered contrast and opacity for "Behind".

2. TYPOGRAPHY AND SYLLABLE/WORD ANIMATION
- Use a classic high-contrast editorial serif in off-white or pale silver with a soft diffused glow.
- Stack short left-aligned lowercase lyric lines, 2-4 lines per phrase.
- Preserve original wording, capitalization, hyphenation, and diacritics.
- Reveal progressively in sync with vocals through short words, initial letters, partial syllables, or sub-word fragments that complete in place.
- Keep anchored text steady.
- Clear completed phrases with a fast horizontal motion-blur or wipe sweep before starting the next phrase.
- Keep parenthetical ad-libs small and low-contrast.

3. LYRIC-DRIVEN SINGLE OBJECT AND SUBDUED LOOK
- Derive the core theme and emotional conflict from the complete lyrics.
- Select one unified object or seamless hybrid object that represents that meaning.
- State the chosen symbol and a one-sentence theme mapping before generating.
- Use subdued saturation, soft ambient lighting, and a dark moody background.
- Use no clutter, extra props, or harsh neon edges.
- Keep the lyrics as the clear focal point.

4. ATMOSPHERE, TYPOGRAPHY, AND MOTION REMEDIATION
- Use a continuous deep-charcoal gradient with no hard floor seam or clipped reflection.
- Do not generate vector rings, bubbles, uniform spheres, rigid rain streaks, or flat oval primitives.
- Use fine grain, sparse dust, or soft out-of-focus bokeh at low opacity instead.
- Use a tall, slender, high-contrast editorial serif such as Cormorant Garamond, Bodoni Moda, or Playfair Display.
- Use off-white/pale-silver text and remove arbitrary tan, amber, or gold highlights.
- Animate the symbolic object only through slow ambient motion such as breathing scale or gentle float.
- Group lyrics by complete semantic clauses and clear full 2-4 line blocks with a 200-300ms horizontal motion-blur sweep.

Lyrics:
[Paste exact lyrics here]

Aspect Ratio: 16:9
Placement: [Beside / Behind]
```
