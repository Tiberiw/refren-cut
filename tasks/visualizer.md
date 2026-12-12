<!--
Implementation brief for Claude Code.
This task adds a music visualizer mode to Refrencut.
-->

# Task: Music lyric visualizer

## Objective

Build a vertical, TikTok/Reels/Shorts-ready music visualizer that is visually energetic, readable, and synchronized to the song.

The visualizer must feel like a finished music-video eyecandy visual, not a plain lyrics overlay. It should combine live lyric motion, impactful typography, beat-synchronized effects, raindrop motion, and meaningful transparent image assets.

## Strict generated-visualizer frame

For the generated lyric-visualizer experience, every generated image and visualizer scene is **strictly 16:9 landscape**.

- Target frame: `1920×1080`
- Aspect ratio: exactly `16:9`
- Do not generate `3840×2160`, `9:16`, `1:1`, vertical, or square artwork
- Do not letterbox or compose an existing vertical/portrait asset as a 16:9 scene
- Do not present portrait or square dimensions as generated-image alternatives
- Adapt only the internal 16:9 layout to the available runtime size

For generated assets, export or scale proportionally to 16:9. The final composition may be displayed in a responsive preview, but the underlying visual asset and scene geometry must remain 16:9.

### 16:9 spatial division

- **Left / left-center lyric zone:** approximately `8%-58%` of the frame width
- **Right symbolic-object zone:** approximately `62%-95%` of the frame width
- Vertically center the right-side object
- Keep clean negative space between the object and lyric column
- Do not overlap text with the symbolic object
- Use soft dark, blurred, or textured backing behind the left typography when needed

The 16:9 scene uses these zones for every generated visualizer preset:

- Left: title and main lyrics
- Right: exactly one lyric-driven symbolic object or rotating prop
- Both: restrained, dark, cohesive visual treatment with lyrics as the focal point

## Output

Create six selectable lyric-visualizer styles. Styles A-E follow the specifications below exactly. Style F is a required sixth template slot, but no visual specification was provided for it: do not invent a style or substitute an earlier style silently. Mark it as **Style F — reference image not yet provided** until the user supplies one.

Each style must use the strict 16:9 generated-visualizer frame described below. Do not add square or portrait output modes for generated images. Preserve the key visual treatment of the selected style while adapting it to the 16:9 scene.

## Style specifications

Implement a separate, recognizable preset for every style.

### Style A — Rain-Glass Neon & Ripple Reflection

- Make a dark black base composition.
- Keep lyrics in the strict 16:9 left zone at approximately `8%-58%` width.
- Keep the symbolic visual or its rain-glass reflection region in the right zone at approximately `62%-95%` width.
- Add water droplets and condensation across the foreground.
- Add a lower horizontal reflection band occupying approximately `70%-100%` of the frame height.
- Mix heavy all-caps display, stencil, and distressed white text with a handwritten or brush-style script in electric cyan/blue `#38B6FF`.
- Place lyrics in rhythmic clusters of 2-4 lines.
- Add soft neon glow to script and highlighted words.
- Create a wavy or rippled vertical mirror reflection of the lyric composition at the bottom.
- Keep the typography readable over droplets and reflections.
- Scene format: strict 16:9 widescreen.

### Style B — Vintage Film Reel & Starfield

- Use a dark ground with subtle floating dust and star particles.
- Put the lyric typography in the strict 16:9 left or left-center zone occupying approximately `8%-58%` of the frame width.
- Use classic editorial serif text in off-white `#F2F2F2`.
- Show short 1-4 word phrases in sequential cuts or fades.
- Put a distressed monochrome or sepia film reel and torn celluloid strip in the right zone, approximately `62%-95%` of the frame width.
- Keep the film texture understated rather than obscuring the text or making the frame muddy.
- Scene format: strict 16:9 widescreen.

### Style C — Monochrome Subway Portrait & Motion Blur

- Use a high-contrast black-and-white photo or video of a person with long hair inside a graffiti-marked subway car as the right-side visual.
- Crop and mask this subject inside the right zone, approximately `62%-95%` width, rather than making the full 16:9 frame a portrait.
- Keep main lyrics in the left zone at approximately `8%-58%` width.
- Use bold, all-caps, condensed sans-serif white text in the left lyric column, with no text crossing into the right-zone subway image.
- Keep the lyric column readable across approximately `45%-75%` of the frame height.
- Switch lyric phrases rapidly on vocal beats.
- Apply strong directional or radial motion-blur streaks.
- Add controlled monochrome film grain.
- Do not allow motion blur or grain to reduce lyric readability.
- Scene format: strict 16:9 widescreen; compose the subway portrait or video crop as a right-side vertical object or masked right-zone scene rather than changing the overall frame to 9:16.

### Style D — Jewel-Case CD & Editorial Serif

- Use a black background.
- Split the composition into two zones:
  - left: lyric typography across approximately `8%-58%` of the width
  - right: a clear plastic CD jewel case across approximately `62%-96%` of the width
- Put "Nota de Plata" graphic artwork on the CD or jewel-case artwork.
- Use a classic high-contrast editorial serif in white.
- Begin with an initial crimson/red wash or tint, then settle into crisp white contrast.
- Show short lyric lines sequentially on the left.
- Render the jewel case as a clear object with visible reflections and realistic edges.
- Scene format: strict 16:9 widescreen.

### Style E — Multi-Color Neon Kinetic Typography

- Use a near-black textured background in `#070709`.
- Add faint floating specks.
- Keep kinetic lyrics in the strict 16:9 left zone at approximately `8%-58%` width.
- Keep the unified symbolic visual or a restrained neon-object reflection in the right zone at approximately `62%-95%` width.
- Combine bold rounded typography with short, punchy kinetic text movements.
- Use a mix of vivid neon colors, including white, magenta, cyan, hot pink, lime green, yellow, and orange where appropriate.
- Match color changes to lyric impact or beat accents.
- Add colored glow halos around selected words or lines.
- Keep the movement bold and energetic without causing unreadable overlap.
- Scene format: strict 16:9 widescreen.

### Style F — Reference Pending

- Do not guess or generate a replacement look for this style.
- Show this style in the selector only after the implementation has a clear reference or written specification.
- Before it is specified, use an explicit disabled "Reference pending" state.
- Do not silently alias Style F to Style A, B, C, D, or E.
- Even if Style F is later specified, the implementation must keep it in the strict 16:9 generated-image frame.

## Typography and lyrical reveal rules

Use this as the default typography system for generated 16:9 lyric visualizers.

### Typeface character

- Use a classic, high-contrast editorial serif.
- Character should include tall, slender vertical strokes, delicate serifs, and fine contrast.
- Use off-white or pale-silver text with a soft diffused glow against dark areas.
- Avoid novelty fonts for the main lyric column unless the selected visual style explicitly calls for a secondary emphasis font.

### Hierarchy and casing

- **Title block:** when present, stack a tall, condensed uppercase serif title above a smaller lowercase serif subtitle or artist credit.
- Give the subtitle lighter weight and wider letter spacing.
- **Main lyrics:** use lowercase editorial serif and left-align them in the narrow left column.
- Preserve supplied diacritics and hyphenation, including Romanian forms such as `Făt-Frumos`.
- **Ad-libs:** render parenthetical lines such as `(cupidon, cupidon)` as smaller, lower-contrast lowercase serif text.
- Place ad-libs lower near the bottom-center during intro or accent beats.
- Move main left-column buildup in only after the intro/ad-lib section has completed.

### Line wrapping and spacing

- Build phrases from short stacked lines, typically 2-4 lines per phrase.
- Separate words and lines clearly.
- Keep wrapped lines compact and readable inside the `8%-58%` text zone.
- Do not break words solely to fit unless syllable reveal behavior requires a visible fragment.

### Progressive syllable and word reveal

- Never use an instant full-line pop-in for the main lyric.
- Reveal text piece by piece in sync with the vocal cadence.
- Alternate between:
  - Short whole words
  - Initial letters
  - Partial syllables
  - Opening fragments that complete in place
- Words may enter segmented. For example, an opening letter or syllable can appear first and fill out into the full word.
- Short clauses may accumulate step by step.
- Earlier revealed words and lines remain anchored while later words or wrapped lines append below or beside them.
- Do not continuously reflow anchored text unless a completed block is being cleared.

### Phrase clearing

- When a 2-4 line phrase completes, retain it briefly for a readable hold.
- Clear the completed block with a fast horizontal motion-blur or wipe transition.
- Prefer a sweep across the text zone rather than a vertical fall, bounce, or random exit.
- May carry a short lead-in fragment into the next phrase.
- Start the following phrase only after the previous block has cleared sufficiently.

## Inputs

The visualizer receives:

- An audio track
- Lyric text
- A list of uploaded video clips, where available
- Optional transparent PNG/WebP assets that contain one meaningful object with no background, such as a flower, pawn, or tree
- Optional visual references supplied by the user
- User-provided font preferences, where the existing caption-style controls are applicable

### Asset and reference handling

- Treat every visual reference as stylistic guidance for the selected preset.
- Do not copy a user reference's logos, people, or copyrighted art as a direct recreation unless the user provides ownership or a permitted demo asset.
- Use uploaded PNG/WebP assets only where a composition calls for a meaningful object.
- If no reference or asset is available, provide a tasteful generated fallback based only on the named style.
- Use CSS, SVG, Canvas, or Remotion primitives for raindrops, specks, reflections, blur, grain, borders, and film textures; do not create fake assets named as supplied files.
- Label demo placeholders clearly during development.

## Lyric-derived symbolic visual element

When the visualizer needs a central generated or selected object, determine that object from the lyrics before choosing an image style or prop.

### Concept selection

1. Read the complete lyrics, including repeated sections, to identify:
   - The central theme
   - The emotional conflict
   - The narrative or relationship between the singer and the subject
   - Repeated images or concrete words that imply a symbol
2. Choose exactly one unified object or one seamless hybrid object that represents the central message.
3. The object must be specific and connected to the lyrics. Do not default to generic music visuals such as headphones, microphones, neon signs, or abstract shapes unless the lyrics genuinely make that object meaningful.
4. Before generating or placing the element, state this in one brief sentence:
   - `Chosen symbol: <object>.`
   - `<One sentence explaining how the object maps to the lyric themes.>`
5. Keep this explanation in debug metadata or a generation prompt. It does not need to appear in the rendered video.

Example concept: for lyrics about regret and the desire to recover lost time, an antique pocket watch containing a small mechanical heart could unify time and emotional damage. Do not use this example unless it fits the supplied lyrics.

### Visual style

- Generate or select one isolated object with a clear silhouette.
- Use subdued saturation and soft ambient lighting.
- Place it on a dark, unobtrusive background.
- Keep the object moody and integrated into the composition rather than bright, glossy, neon, or advertising-like.
- Avoid harsh outlines, neon edging, extra props, and visual clutter.
- Keep every generated asset secondary to the lyrics.

### Placement

Support exactly these two placements:

- `Beside`: place the object in the right zone, approximately `60%-92%` of the frame width, vertically centered, while keeping clean negative space on the left for text.
- `Behind`: place the object near the frame center at lowered contrast and opacity so the lyrics remain fully legible.

Adapt these zones only inside the strict 16:9 frame. Do not use the placement setting to switch the scene to square or portrait.

### Motion

- Use subtle, slow ambient motion for the symbolic element.
- Examples include a ticking watch hand, gentle internal pulse, slow light drift, or very small parallax movement.
- Do not use beat flashes or high-frequency shake on the object.
- Keep the object motion consistent across previews and final renders.

### Asset format

- Prefer a transparent PNG or WebP asset with one meaningful object and no visible background.
- If a transparent asset is not available, use a masked or isolated generated image and validate that no rectangular background seam is visible.
- Never stretch, crop off meaningful detail, or repeat a human likeness unless the task explicitly provides a permitted source asset.
- Use the existing image-aspect-ratio and alpha-channel handling in the composition.

### Inputs

```text
Lyrics:
[Paste lyrics here]

Aspect Ratio: 16:9
Placement: [Beside / Behind]
```

These placeholders are runtime configuration fields, not to be inferred when omitted. Use this fallback behavior:

- Missing aspect ratio: default to `16:9`; never use square or portrait.
- Missing placement: use `Beside` for the strict 16:9 scene unless the selected style already defines a conflicting layout.
- Missing lyrics: do not invent a symbol. Mark the element as disabled until lyrics are available.

## Primary mode: Visualizer

Use this mode when no usable footage is uploaded, or when the user has not uploaded the amount of footage required for the collage mode below.

### Visual direction

- Use a solid or subtly animated black background
- Keep the composition clear and premium
- Make lyrics the visual center of the frame
- Emphasize the most impactful words of every lyric line
- Allow the emphasized words to use larger type, alternate fonts, or stronger contrast
- Animate emphasized words as memorable pop moments
- Use raindrop effects in front of the composition
- Trigger short pop effects on musical beats
- Preserve readability while the effects are active

### Raindrop effect

- Render raindrops and streaks across the foreground
- Keep the effect subtle enough that it does not hide the lyrics
- Avoid a full-screen effect that makes the visual look noisy or repetitive
- Spread, opacity, speed, and size must remain visually controlled

### Transparent-object assets

- Place supplied no-background objects into the scene
- Match an object's size and position to the lyric or song mood
- Use the objects to create depth behind, around, or above the lyrics
- Do not repeat one object continuously unless it supports the mood
- Do not stretch or distort the source assets
- Respect the object's alpha channel

## Lyric behavior

Lyrics must behave like a live performance, not as static captions that highlight one word after another.

### Live lyric layout

- Display lyric groups dynamically as the song progresses
- Give new lines room to enter without pushing existing text into unreadable positions
- Move completed or older lines away gradually
- Avoid abrupt jumps when a line changes
- Keep 2–4 words together when they belong to the same phrase
- Reserve safe space for the lower interface controls and the bottom 15% of the frame

### Timing

- Sync lyric text to the available word timing data
- If word timing is unavailable, derive approximate timing from the lyric structure and do not let text overlap
- Never use a word highlight as the only lyric animation
- Highlight or animate each active word with the existing karaoke timing rules

### Impact words

- Identify impactful words from the lyric content
- Emphasize only a small number of words per line
- Increase visual weight rather than applying a generic preset to every word
- Avoid emphasizing pronouns and unimportant stopwords unless they carry meaning in context
- Keep the exact sung lyrics unchanged
- Preserve Romanian comma-below letters: `ă`, `â`, `î`, `ș`, `ț`

## Beat effects

- Detect beats and downbeats from the existing music-analysis data
- Keep pop effects short and synchronized to beat transients
- Use one primary effect per beat
- Do not combine shake, flash, punch, and strobe at the same moment
- Faces and primary lyric text must remain readable
- No heavy effect should run across the full clip

## Footage mode: slow collage

When uploaded clips have less than 50 seconds of combined usable duration:

- Create a slow-motion collage from every uploaded clip
- Cover the full song or visualizer duration using the available footage
- Slow clips down as needed, but do not reduce them below `0.5×` speed
- Use the available footage evenly rather than repeating one clip too quickly
- Apply the visualizer's live lyric layout and beat effects over the collage
- Prioritize readable motion and meaningful subjects
- Avoid harsh, random cuts
- Use slow color and motion transitions where they improve continuity

## Footage mode: standard

When uploaded clips have 50 seconds or more of combined usable duration:

- Use the existing Refrencut shot-selection and beat-cutting behavior
- Add the visualizer lyric treatment as an overlay
- Keep the existing hook-first and 9:16 crop rules

## Output requirements

- Generated lyric-visualizer images and scenes: exactly `1920×1080`, 16:9
- Existing Refrencut MP4 outputs remain 1080×1920 portrait unless the visualizer is explicitly operating in generated-16:9 mode
- 30 fps
- Same composition used for both preview and final MP4 render
- The final MP4 must match the editor preview
- Supporting assets must be loaded without network calls at render time
- The implementation must work with missing or unavailable image assets

## Design-system constraints

- Work within the existing Refrencut visual-editor design system
- The visualizer itself may use stronger artist-style colors, but UI controls must use only the approved design-system tokens
- The Export button remains the only gradient CTA
- Do not add more accent colors to UI controls
- Preserve the existing caption font pool and caption-style format

## Acceptance criteria

The task is complete when:

- [ ] Six style presets are represented in the UI, with Style F clearly marked pending until a specification is supplied
- [ ] Style A uses rain/glass, neon cyan-blue accents, 2-4 word lyric clusters, and bottom reflection
- [ ] Style B uses the left/center-left editorial-serif lyric zone and the right distressed film-reel/starfield zone
- [ ] Style C uses monochrome subway portrait footage, lower-middle condensed text, motion streaks, and film grain
- [ ] Style D uses the left editorial-serif zone and the right clear CD jewel-case with "Nota de Plata" artwork
- [ ] Style E uses near-black texture, neon kinetic typography, colored glows, and faint floating specks
- [ ] The visualizer renders with no uploaded footage
- [ ] Lyrics are readable and synchronized to the audio
- [ ] Impact words are visibly differentiated
- [ ] Lyrics move live between phrases instead of appearing as a one-after-another static highlight
- [ ] Pop effects occur on beats and remain short
- [ ] The raindrop effect is visible but not distracting
- [ ] Supplied transparent objects render without visible backgrounds
- [ ] Missing assets do not crash the composition
- [ ] A lyric-derived symbolic object is chosen only after theme and narrative analysis
- [ ] The chosen object and one-sentence lyric mapping are stored in debug/generation metadata
- [ ] The symbolic element uses subdued lighting and saturation on a dark background
- [ ] Every generated visualizer image and scene is exactly 16:9; no portrait or square generated frame is offered
- [ ] Generated lyrics occupy approximately `8%-58%` of the 16:9 width
- [ ] The single symbolic object occupies approximately `62%-95%` of the 16:9 width
- [ ] Main lyrics use left-aligned lowercase editorial serif and reveal progressively by word, syllable, or fragment
- [ ] Completed 2-4 line phrase blocks clear with a fast horizontal motion-blur/wipe
- [ ] Ad-libs appear as small lower-contrast parenthetical serif text near the intro/bottom-center area
- [ ] `Beside` placement keeps the object at approximately `60%-92%` width and left text space clear
- [ ] `Behind` placement keeps the object centered and low-contrast enough for readable lyrics
- [ ] Ambient object motion is slow and does not distract or compete with the lyrics
- [ ] Less than 50 seconds of footage produces a slowed collage using the available clips
- [ ] At least 50 seconds of footage uses normal beat-cutting behavior
- [ ] Existing Refrencut clip preview/export remain consistent at 1080×1920, 30 fps
- [ ] Generated 16:9 visualizer preview/export remain consistent at 1920×1080, 30 fps
- [ ] Romanian lyrics preserve `ș` and `ț` correctly

## Verification

Before finishing:

1. Test with no uploaded footage
2. Test with one short MP4 clip
3. Test with multiple short MP4 clips totaling less than 50 seconds
4. Test with multiple clips totaling at least 50 seconds
5. Test with mixed Romanian and English lyric lines
6. Test with missing transparent assets
7. Test with and without word timing data
8. Compare the editor preview against the rendered MP4
9. Test symbolic-element generation or selection with emotional, narrative, and abstract lyrics
10. Test the symbol in both `Beside` and `Behind` placements in the strict 16:9 frame
11. Test with missing lyrics and verify that no invented object is shown
12. Test that a muted symbolic element remains readable behind and beside high-contrast lyrics

## Implementation constraints

- Reuse the existing `Project`, beat markers, caption style, and Remotion composition architecture
- Do not hardcode one fixed lyric layout for every song
- Do not invent a visible asset if the user has not provided one
- Select the symbolic object from the lyric themes; do not choose it from a generic preset or from the selected visual style alone
- Keep the object subdued and secondary to the text
- Do not generate extra props or background clutter for a symbolic object
- Never generate or offer portrait or square imagery for generated visualizer mode
- Keep all generated lyric-visualizer scenes at `1920×1080` equivalent 16:9 geometry
- Do not reinterpret or translate the supplied lyrics
- Keep the implementation modular so that lyric layout, beat effects, raindrops, and asset placement can be adjusted independently

## Ready-to-paste prompt for asset generation

When generating a symbolic image or when asking another model to produce a visual reference, use this prompt format:

```text
Create a 16:9 widescreen lyric visualizer specification and visual asset prompt following these exact rules:

1. ASPECT RATIO AND 16:9 LAYOUT
- Output MUST use a 16:9 landscape aspect ratio, equivalent to 1920x1080.
- Never use 3840x2160, 9:16, 1:1, portrait, or square framing.
- Place lyric typography on the left/left-center, approximately 8%-58% of the frame width.
- Place exactly ONE symbolic visual object on the right, approximately 62%-95% of the frame width, vertically centered.
- Keep clean negative space and zero overlap between the text and object.

2. TYPOGRAPHY AND SYLLABLE ANIMATION
- Use a classic high-contrast editorial serif in off-white or pale silver with a soft diffused glow.
- Use stacked lowercase main lyrics in 2-4 short left-aligned lines.
- Preserve all supplied capitalization decisions, diacritics, hyphenation, and original wording.
- Reveal lyrics progressively in sync with vocals through whole words, initial letters, and short syllable fragments.
- Keep previously revealed text anchored while the block builds.
- Clear a completed phrase with a fast horizontal motion-blur or wipe before starting the next phrase.
- Place parenthetical ad-libs in smaller, lower-contrast lowercase serif near the intro/bottom-center.

3. LYRIC-DRIVEN SINGLE OBJECT
- Read the complete lyrics to identify the central emotional conflict, narrative, bargain, memory, or metaphor.
- Choose exactly ONE unified object or one seamless hybrid object that represents this meaning.
- Before generating the object, provide a one-sentence mapping between the object and the lyric theme.
- Do not choose a generic decorative prop unless it is genuinely supported by the lyrics.

4. SUBDUED LOOK
- Use restrained cohesive saturation, soft ambient lighting, and a dark moody background.
- Avoid harsh neon edges, bright glossy surfaces, cluttered props, and competing detail.
- Keep the object subordinate to the lyric typography.

Lyrics:
[Paste exact lyrics here]

Aspect Ratio: 16:9
Placement: [Beside / Behind]
```