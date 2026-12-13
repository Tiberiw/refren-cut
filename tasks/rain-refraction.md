<!--
Technical Implementation Specification for Claude Code.
Target: Refrencut (Remotion 16:9 Lyric Visualizer)
Feature: Realistic Raindrop Refraction Lens Effect (Deterministic, Offline-Ready)
-->

# Technical Specification: Realistic Raindrop Refraction Lens Effect

## 1. Objective & Architectural Context

Replace the existing synthetic vector raindrop/bubble overlay with a physically plausible **optical refraction lens system** inside the `1920×1080` (`16:9`, `30 fps`) Remotion visualizer composition.

Water droplets on glass must bend, magnify, and subtly invert the underlying scene pixels (background gradient, symbolic object, and optionally the lyric layer) rather than merely drawing flat white streaks or circular outlines on top.

### Critical Remotion Constraints
* **Strict Frame Determinism:** Remotion renders frames in parallel across headless Chromium workers. All droplet positions, gravity trails, and condensation states must be computed as pure mathematical functions of `frame` (`useCurrentFrame()`) and `fps` (`useVideoConfig()`). Never use `requestAnimationFrame`, `Date.now()`, or unseeded `Math.random()`.
* **Zero Render-Time Network Calls:** Do not fetch external textures or shaders over HTTP at render time. Use either a bundled local displacement map via `staticFile()` or a deterministic procedural `<canvas>` generator.
* **Lyric Legibility Protection:** Refraction must not distort the left-side editorial serif typography (`8%–58%` width) into illegibility.

---

## 2. Implementation Architecture Schema

Because Remotion renders standard React DOM elements (HTML/CSS typography, `<Img>`, `<Video>`), choose the rendering path based on whether the refraction must bend live DOM text or only the background/object layer:

| Architecture Option | Technical Mechanism | Pros for Remotion | Limitations | Recommended Use |
| :--- | :--- | :--- | :--- | :--- |
| **Option A: SVG `<feDisplacementMap>` + Procedural Canvas Map (Primary)** | A hidden `<canvas>` draws deterministic teardrop normal/displacement data (Red = X offset, Green = Y offset) into a Data URL or `CanvasTexture` fed into an SVG `<filter>`, applied via CSS `filter: url(#rain-lens)` to the scene wrapper. | Natively refracts **live HTML/CSS lyrics, `<Img>`, and `<Video>`** in Chromium without needing WebGL DOM-to-texture hacks; lightweight and deterministic. | Subtle chromatic aberration and complex specular highlights require a secondary composite layer on top. | **Default recommendation** for Refrencut's React/DOM Remotion compositions. |
| **Option B: WebGL2 / GLSL Fragment Shader** | A `<canvas>` WebGL2 context (or `@remotion/three`) loads the background and symbolic object as textures and runs a fragment shader that computes analytical teardrop normals, UV refraction, Fresnel rim lighting, and micro-blur. | Highest optical realism (true lens inversion, edge speculars, subtle chromatic dispersion, smooth trailing droplets). | Cannot directly sample live HTML/CSS DOM text; lyrics must either sit *above* the WebGL canvas (unrefracted) or be rasterized into a texture. | Use when refracting **background + symbolic object only**, keeping lyrics crisp on a layer above. |

---

## 3. Optical & Mathematical Specification (Teardrop Geometry)

To eliminate the artificial "floating bubble" look, droplets must follow physical glass-adhesion geometry rather than perfect circles.

### 3.1. Droplet Morphology
* **Elongated Teardrop Profile:** Each primary droplet should have an aspect ratio of approximately `1 : 1.4` to `1 : 1.7` (taller than it is wide), with a slightly fuller, heavier bottom lobe and a tapered top.
* **Micro-Condensation Field:** Surround the primary droplets with a sparse, static or near-static field of tiny micro-droplets (`2px–5px`) at very low displacement strength to give the glass tactile depth.
* **Deterministic Gravity Trails:**
  * Assign each droplet a deterministic seed (`mulberry32` or hash of droplet index).
  * Compute vertical position `y(frame)` using a stepped/stuttering downward slide (simulating surface tension break-and-stick behavior) rather than uniform linear velocity:
    $$y(t) = y_0 + v \cdot t + A \cdot \sin(\omega t + \phi)$$
  * Leave a faint, narrow, fading trail of micro-beads behind moving droplets.

### 3.2. Normal / Displacement Encoding (RGB Channels)
For every pixel inside a droplet's local UV space $(u, v) \in [-1, 1]$:
* **Red Channel (Horizontal Displacement $\Delta X$):** Encodes horizontal surface slope. Neutral (no displacement) = `128` (`0.5`). Left edge > `128`, right edge < `128` to create convex lens magnification.
* **Green Channel (Vertical Displacement $\Delta Y$):** Encodes vertical surface slope. Neutral = `128` (`0.5`). Top edge > `128`, bottom edge < `128`, weighted slightly lower to match the teardrop's center of mass.
* **Background (Dry Glass):** Solid neutral `rgb(128, 128, 128)` so non-droplet areas experience zero pixel displacement.

---

## 4. Layering & Lyric Safe-Zone Schema (`1920×1080`)

| Layer Order (Bottom → Top) | Element | Optical Treatment |
| :--- | :--- | :--- |
| **1. Base Scene** | Dark atmospheric gradient (`#08090B`–`#111318`) + Right-side symbolic object (`62%–95%` width). | Apply a very subtle base defocus (`blur(1.2px)`) to simulate looking through damp glass; droplets will refract and sharpen local details. |
| **2. Lyric Layer** | Left-aligned editorial serif lyrics (`8%–58%` width). | Place either *inside* the refracted container (with safe-zone attenuation) or *above* the refracted background if maximum sharpness is prioritized. |
| **3. Refraction Pass** | SVG `<feDisplacementMap>` (Option A) or WebGL2 shader (Option B). | Set `scale` conservatively (`8` to `18` px in `1920×1080` space) so edges bend organically without tearing text strokes. |
| **4. Specular & Rim Pass** | Secondary `<canvas>` overlay (`mix-blend-mode: screen`, `opacity: 0.25–0.35`). | Draws only the faint, soft crescent highlight on the upper-left/bottom-right rim of each teardrop and a subtle dark contact shadow underneath so droplets catch ambient light. |

### Lyric Safe-Zone Attenuation (`8%–58%` Width)
* Reduce primary droplet spawn density by **50%–65%** inside the `8%–58%` horizontal lyric zone.
* Multiply displacement strength by `0.35` over the lyric zone (or exclude large droplets from crossing the active text bounding box) so serif stems and Romanian diacritics (`ă`, `â`, `î`, `ș`, `ț`) remain crisp.

---

## 5. Recommended Modular File Structure

Implement the effect as a self-contained, reusable Remotion module so it can be toggled or tuned per visualizer preset:

```text
src/visualizer/effects/rainRefraction/
├── dropletEngine.ts          # Seeded PRNG + deterministic teardrop state(frame, fps)
├── displacementCanvas.ts     # Renders RGB normal/displacement map + specular pass to offscreen canvas
├── RainRefractionLayer.tsx   # Remotion component wrapping children with SVG <feDisplacementMap> + specular overlay
└── rainPresets.ts            # Tuned parameters per style (e.g., Style A dense vs. Editorial sparse)
```

---

## Implementation notes (Claude, 13 Dec)

- **Option A.** A procedural displacement map is drawn per frame from the seeded droplet engine and fed to an SVG `<feDisplacementMap>` that wraps the base scene (background + object), with a 1.2 px base defocus. The map is half resolution (960×540), scaled into the filter region. It is turned into an image, and the render waits for it to decode (`delayRender`), so the MP4 and the preview match frame for frame.
- **The lyric layer sits above the refracted scene**, unrefracted, for maximum sharpness. Primary drops are 60% sparser in the 8–58% zone, and the displacement there is ×0.35, because drops still bend the backing behind the text.
- **The specular and rim pass** is a canvas with `mix-blend-mode: screen` at 0.3 opacity: a soft crescent highlight and a faint contact shadow per drop.
- **Weather is a choice in the visualizer tree again:** `rain` (this lens) or `dry` (texture only: grain, faint scratches, sparse dust, bokeh). The 4 drafts include 2 of each.
