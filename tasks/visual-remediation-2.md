# Non-Text Visual Remediation (round 2, 13 Dec)

Scope: non-text visual layers of the generated 1920×1080 (16:9, 30 fps) visualizer only: asset blending, raindrop
optics, atmospheric depth, the symbolic object and its motion. Typography, font pairing and lyric timing are out of
scope.

Source: the user's brief (below, as given; it was cut off inside §3.1) plus the feedback from the end-to-end test job
`1c8544a3` (13 Dec: drafts scored 8.8 / 8.8 / 8.5 / 6.3).

## 1. Feedback from job 1c8544a3

- **Draft 2 scored 6.3** ("clean typography and good lyric sync…, though the static asset remains quite minimal"). It
  was the plainest branch of the tree: black & white object + off-white accent + dry. In the frame grid it is the
  flattest of the four.
- **Rain reads as hollow crescents on flat black.** Refraction needs tonal variation behind the drops to be seen.
- **The object reads as static.** The breathing motion was ±1.5% scale and ±2 px: below what the eye notices.
- **The symbol was abstract:** "an origami blossom folded from a glossy photograph". Moody, but not immediately
  recognisable as the song's message.
- **The object image's background is slightly lighter than the canvas,** so a faint shape of the image shows where
  the feather mask is still opaque.

## 2. The brief (as given)

| Visual layer | Defect observed | Target visual standard | Concrete technical implementation |
| :--- | :--- | :--- | :--- |
| **Right-side asset blending** | A faint rectangular bounding box (`#0E1011`) is visible around the metallic object against the canvas black (`#07080A`), and the bottom edge abruptly clips the object's faint reflection. | Seamless integration where the object and its soft shadow emerge organically from the dark background with zero visible seams or hard edges. | Apply a soft elliptical radial alpha mask (`radial-gradient(ellipse at center, black 42%, transparent 78%)`) to the asset container and crush the asset's black point (`filter: brightness(0.92) contrast(1.12)`) so outer pixels match `#07080A`. |
| **Symbolic object selection** | The metallic origami shape is aesthetically moody but thematically abstract and disconnected from lyrics about apologies, regret and erasing the past. | **One** unified, immediately recognisable object derived directly from the song's core emotional conflict. | Enforce lyric-first concept selection before asset generation (e.g. an antique pocket watch, a weathered key, or a single fading photograph for regret and time) rather than abstract geometric forms. |
| **Symbolic object motion** | The right-side object remains completely static across the runtime, so the right half of the frame feels frozen. | Continuous, slow, non-distracting ambient motion that gives the scene physical presence without competing with the lyrics. | Drive a deterministic transform from `useCurrentFrame()`: a slow breathing scale (`1.0 → 1.035`) and a gentle vertical drift (`±3px`) over an 8–10 s sine cycle (`sin(2π·frame / (fps·9))`). |
| **Raindrops on solid black** | Droplets on the left read as crisp, hollow, curved crescent outlines floating over flat black, because refraction cannot be perceived without underlying tonal variation. | Soft, physically grounded droplets with varied depth of field and subtle specular highlights that bend faint ambient light. | Lower the specular rim opacity to `0.12–0.18`, blur background/smaller droplets by `0.8–1.5px` for depth of field, and add faint dark atmospheric mist/gradient behind the left zone so droplets have luminance to refract. |
| **Background atmospheric depth** | Uniform flat black (`#07080A`) behind the left zone gives no tonal texture for refraction or depth separation. | Deep, subtle atmospheric space with ultra-low-contrast tonal movement and no 8-bit banding. | A subtle dark radial/linear backdrop gradient (`#07080A` → `#0E1117`) with ultra-low-opacity (5–8%) slow-drifting fBm mist and deterministic luminance-aware film grain (`0.03–0.04` intensity). |

§3.1 (seamless asset integration): wrap every right-zone symbolic image in a masked container so no straight top,
left, right or bottom image border can ever appear:

```css
.symbolic-object-container {
  mask-image: radial-gradient(ellipse 68% 68% at 50% 50%, #000000 42%, transparent 78%);
}
```

(The rest of the brief was not received.)

## 3. Implementation notes (decisions)

- **Blending.** The object layer gets the brief's grade, `brightness(0.92) contrast(1.12)` (grayscale first for the
  black & white draft), which crushes the image's near-black background to black. It is drawn with
  `mix-blend-mode: lighten` over the backdrop, so any pixel darker than the backdrop is invisible: no box, no hole,
  whatever the image model put behind the object. The mask keeps the brief's 42% → 78% stops on an ellipse sized to
  the object zone of our full-frame image (the image is 1920×1080 with the object on the right, so "at 50% 50%" of
  the container is the object's centre, ~74% 48% of the frame). The reflection reuses the same masked layer, so its
  edge fades instead of clipping.
- **Symbol.** `prompts/symbol.md` now requires an everyday, physical object a viewer names in two words, preferably
  one the lyrics mention or directly imply, and refuses abstract, geometric, folded-paper/origami, sculpture or
  "made of" hybrids. Examples from the brief: pocket watch, weathered key, a single fading photograph.
- **Motion.** `ambientMotion`: scale `1 + 0.0175·(1 − cos(2πt/9))` (1.0 → 1.035) and `dy = 3·sin(2πt/9)` px.
- **Raindrops.** Rim highlight opacity 0.3 → 0.15. Drops are split by size: drops under 6 px radius (at 1920) and all
  trail beads go on a "far" highlight canvas blurred 1.2 px; larger drops stay on a "near" canvas blurred 0.6 px.
  Contact shadows 0.6 → 0.4 (on black they read as holes).
- **Depth.** The backdrop becomes `radial-gradient(ellipse at 30% 45%, #0E1117, #07080A)`: the lighter part sits
  behind the lyric zone, where the drops are. The fBm mist is now two passes, both inside the rain lens so drops
  refract them: the object-zone haze (8%) and a left-zone mist (6%), drifting slowly.
- **Grain.** The visualizer's grain intensity is clamped to 0.03–0.04 (preset A's 0.025 → 0.03).
- **Draft spread (feedback).** The black & white draft now always has rain (or a neon word further down the list);
  the four drafts are colour+neon+rain, mono+plain+rain, cd+neon+dry, colour+plain+dry. Still 2 neon / 2 plain and
  2 rain / 2 dry.

## 4. Done when

- Tests: motion range and period; grain clamp; depth split of drops; the 4-draft spread (no mono + plain + dry); the
  symbol prompt refuses abstract/origami forms and asks for a recognisable object.
- A render of the rain and dry drafts: no visible image box in a brightened crop; drops soft, not hollow rings; the
  object visibly breathes between two frames 4.5 s apart; render time not worse than before (44 s / 11 s per 8 s).
- A new end-to-end job with the same inputs as `1c8544a3`.

## 5. Follow-up (user, after job 4d62c3e6)

- **"The rain drops are white lines from the top of the screen to the bottom."** Those were the texture layer's
  full-height film scratches, not the rain. Removed (`scratches` deleted; the texture keeps bokeh and dust).
- **"I really liked the reflections from the writing."** The lyrics sat at 42% of the height, so their mirror across
  the floor line (80%) fell below the frame. The lyric block now stands on the floor: its bottom edge at 78%
  (`LYRIC_FLOOR`), just above the mirror line (`REFLECT_AT`), so the words reflect inside the same feathered band
  that already fades the object's reflection into darkness (nothing about that fade changed). Ad-libs move to the
  top centre, off the mirror line.
- **"Now they are invisible."** Rims at 0.15 plus blur made the drops vanish at normal size. Each drop is now
  painted the way water on a window looks against a dark scene (`dropPaint`): a nearly clear body, a soft glow
  filling its lower half (the lens flips the light from above), a short curved highlight along the upper-left edge
  and a dark outline. Tried and rejected on the way: a white outline (reads as soap bubbles) and a thin lower arc
  plus a glint dot (reads as a smiley face). Editorial preset: 48 drops, 22-62 px (was 40, 20-54).
