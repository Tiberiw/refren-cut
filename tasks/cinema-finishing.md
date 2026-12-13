<!--
Technical Implementation Specification for Claude Code.
Target: Refrencut (Remotion 16:9 Lyric Visualizer)
Feature: Cinema Finishing Pipeline (Halation, Directional Phrase-Sweep, Luminance-Aware Grain & Vignette)
-->

# Technical Specification: Cinema Finishing & Post-Processing Pipeline

## 1. Objective & Architectural Context

Implement a deterministic, multi-pass post-processing and transition pipeline for the `1920×1080` (`16:9`, `30 fps`) Remotion lyric visualizer. This pipeline elevates raw DOM typography, dark gradients, and right-side symbolic objects into a cohesive, filmic visual composition without compromising the legibility of the left-column editorial serif lyrics (`8%–58%` width).

### Mandatory Remotion Invariants
* **Strict Frame Determinism:** Every noise seed, halation pulse, and directional blur velocity must be computed exclusively from `frame` (`useCurrentFrame()`), `fps` (`useVideoConfig()`), and pre-computed audio-analysis arrays. Never use `Math.random()`, `Date.now()`, or `requestAnimationFrame`.
* **Zero Render-Time Network Calls:** All shaders must be compiled from bundled inline GLSL strings or local `.glsl` modules.
* **Exact Frame Geometry:** Maintain `1920×1080` (`16:9`) internal buffer geometry with pixel-identical parity between editor preview and final H.264 MP4 render.
* **Lyric & Diacritic Preservation:** Finishing passes must preserve the crispness of slender editorial serif strokes and Romanian diacritics (`ă`, `â`, `î`, `ș`, `ț`).

---

## 2. Master Compositing & Execution Order Schema

To prevent optical artifacts—such as film grain being blurred by halation, or phrase-exit motion blur affecting the static symbolic object—execute the rendering passes in the following strict sequence:

| Stage | Pass Name | Scope | Rendering Mechanism | Primary Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Base Scene & fBm Drift** | Full Frame (`1920×1080`) | DOM / Canvas / WebGL | Dark gradient backdrop (`#08090B`–`#111318`), right-zone symbolic object (`62%–95%`), and subtle masked atmospheric drift. |
| **2** | **Lyric & Directional Sweep** | Left Lyric Zone (`8%–58%`) | SVG `<filter>` / GLSL 1D Blur | Progressive lowercase serif reveal; applies horizontal directional motion blur + micro-chromatic split **only** during `200–300ms` phrase exits. |
| **3** | **Optical Glass (Optional)** | Full Frame (Attenuated Left) | SVG `<feDisplacementMap>` | Raindrop refraction lens pass with `8%–58%` safe-zone attenuation. |
| **4** | **35mm Halation & Bloom** | Global Master Pass | WebGL2 / Post-Process FBO | Extracts high-luminance text/object highlights (`luma > 0.78`) and blends a tight core glow + wide atmospheric spread. |
| **5** | **Luminance-Aware Grain** | Global Master Pass | WebGL2 Fragment Shader | Applies deterministic, midtone-weighted monochrome film grain to eliminate 8-bit H.264 gradient banding. |
| **6** | **Anamorphic Vignette** | Global Master Pass | WebGL2 / CSS Overlay | Subtle edge falloff (`0.85–1.0`) that anchors the composition without darkening the `8%–95%` active zones. |

---

## 3. Shader & Effect Specifications

### 3.1. Pass A: Directional Motion-Blur & Micro-Chromatic Split (Phrase-Clearing Sweep)

Instead of a static in-place dissolve, completed 2–4 line lyric blocks exit via a fast (`200–300ms`, `6–9` frames at `30 fps`) horizontal sweep.

* **Kinematic Curve:** Drive exit progress $p \in [0, 1]$ using a cubic ease-in curve ($p = t^3$).
  * Horizontal translation: $\Delta x = -48\text{px} \cdot p$
  * Blur radius (velocity-coupled): $\sigma_x = 18\text{px} \cdot \sin(\pi \cdot p)$ (peaks mid-sweep, zero at rest)
  * Opacity: $\alpha = 1.0 - p^{1.5}$
* **1D Horizontal Sampling (GLSL Reference):**

```glsl
// 1D Horizontal Motion Blur with Micro-Chromatic Split
uniform sampler2D uTexture;
uniform vec2 uResolution;
uniform float uVelocity; // 0.0 at rest, peaks at 1.0 during phrase exit

vec4 directionalSweep(vec2 uv) {
    if (uVelocity <= 0.001) return texture(uTexture, uv);

    const int SAMPLES = 9;
    float spread = (18.0 * uVelocity) / uResolution.x;
    float chromaShift = (2.5 * uVelocity) / uResolution.x;

    vec3 accum = vec3(0.0);
    float alphaAccum = 0.0;

    for (int i = 0; i < SAMPLES; i++) {
        float offset = (float(i) / float(SAMPLES - 1) - 0.5) * spread;
        // Shift Red slightly ahead and Blue slightly behind along the sweep vector
        float r = texture(uTexture, uv + vec2(offset - chromaShift, 0.0)).r;
        float g = texture(uTexture, uv + vec2(offset, 0.0)).g;
        float b = texture(uTexture, uv + vec2(offset + chromaShift, 0.0)).b;
        float a = texture(uTexture, uv + vec2(offset, 0.0)).a;

        accum += vec3(r, g, b);
        alphaAccum += a;
    }
    return vec4(accum / float(SAMPLES), alphaAccum / float(SAMPLES));
}
```

* **DOM/SVG Fallback (For Live HTML Typography):** When rendering lyrics directly in the React DOM rather than a WebGL texture, apply an SVG `<feGaussianBlur stdDeviation="${blurX} 0" />` paired with `transform: translateX(${dx}px)` and `opacity: ${alpha}` exclusively to the exiting phrase container.

### 3.2. Pass B: 35mm Film Halation & Dual-Stage Bloom

Replaces flat CSS `text-shadow` with a photographic light-bleed that makes off-white editorial serif lettering (`#F2F2F2`) and subtle right-side object highlights feel optically captured.

* **Luminance Threshold:** Extract only pixels exceeding `luma > 0.78` using a soft knee (`smoothstep(0.72, 0.92, luma)`) so dark backgrounds and muted midtones remain completely clean.
* **Dual-Stage Blur Radii:**
  * **Tight Core Glow:** `4px` separable Gaussian blur at `0.18` intensity (pure pale silver `vec3(0.95, 0.97, 1.0)`).
  * **Wide Atmospheric Halation:** `22px` separable Gaussian blur at `0.08` intensity (configurable tint per style: cool silver for Editorial/Style B, faint warm crimson `vec3(1.0, 0.78, 0.75)` for Style D's opening wash).
* **Audio Reactivity:** Modulate total bloom intensity by $\pm 10\%$ using smoothed vocal RMS energy so the text subtly "breathes" without strobing.

### 3.3. Pass C: Luminance-Aware Film Grain (Anti-Banding Pass)

Eliminates 8-bit H.264 compression banding across dark `#08090B`–`#111318` gradients while keeping pure blacks deep and white typography razor-sharp.

* **Deterministic Frame Hash:** Compute per-pixel noise from `(gl_FragCoord.xy, uFrame)` so frame N is identical across every render worker.
* **Midtone Bell-Curve Weighting:**

```glsl
uniform float uFrame;
uniform float uGrainIntensity; // Default: 0.035 (3.5%)

float hash13(vec3 p3) {
    p3 = fract(p3 * 0.1031);
    p3 += dot(p3, p3.zyx + 31.32);
    return fract((p3.x + p3.y) * p3.z);
}

vec3 applyLuminanceGrain(vec3 color, vec2 fragCoord) {
    float luma = dot(color, vec3(0.2126, 0.7152, 0.0722));
    // Bell curve: strongest in dark-midtones, tapers to 0 in pure black and pure white
    float weight = 4.0 * luma * (1.0 - luma);
    float noise = hash13(vec3(fragCoord, mod(uFrame, 1000.0))) - 0.5;
    return clamp(color + noise * uGrainIntensity * (0.25 + 0.75 * weight), 0.0, 1.0);
}
```

### 3.4. Pass D: Subtle Anamorphic Vignette

Unifies the left lyric column and right symbolic object inside a single optical frame.

* **Falloff Curve:**

```glsl
vec2 centered = (uv - 0.5) * vec2(1.7778, 1.0); // Aspect-corrected for 16:9
float dist = length(centered);
float vignette = 1.0 - smoothstep(0.65, 1.35, dist) * 0.28; // Max 28% darkening at extreme corners
color *= vignette;
```

---

## 4. Uniform Contract & Preset Configuration Schema

Expose a typed configuration object so each visualizer preset (Styles A–E) can tune the finishing pipeline without duplicating shader code:

```ts
export interface CinemaFinishingConfig {
  /** 35mm Halation & Dual-Stage Bloom */
  halation: {
    enabled: boolean;
    threshold: number;       // Default: 0.78
    coreIntensity: number;   // Default: 0.18
    wideIntensity: number;   // Default: 0.08
    tintHex: string;         // e.g., '#EEF3FF' (Editorial) or '#38B6FF' (Style A)
    rmsModulation: number;   // Default: 0.10 (max ±10% vocal reactivity)
  };
  /** Directional Phrase-Sweep Exit */
  phraseSweep: {
    durationFrames: number;  // Default: 8 frames (~266ms at 30fps)
    maxBlurPx: number;       // Default: 18
    translateXPx: number;    // Default: -48
    chromaSplitPx: number;   // Default: 2.5
  };
  /** Luminance-Aware Film Grain */
  grain: {
    enabled: boolean;
    intensity: number;       // Default: 0.035 (Range: 0.02 - 0.06)
    monochrome: boolean;     // Default: true
  };
  /** Global Vignette */
  vignette: {
    enabled: boolean;
    strength: number;        // Default: 0.28
  };
}
```

### Preset Parameter Matrix

| Parameter | Editorial Default | Style A (Rain-Glass) | Style B (Vintage Film) | Style C (Subway) | Style D (CD Jewel) | Style E (Neon Kinetic) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Halation Core / Wide | 0.18 / 0.08 | 0.26 / 0.14 | 0.15 / 0.07 | 0.10 / 0.04 | 0.16 / 0.08 | 0.30 / 0.16 |
| Halation Tint | `#EEF3FF` | `#38B6FF` | `#F5EFE6` | `#FFFFFF` | `#FFE8E8` | Dynamic (Word Hue) |
| Phrase Sweep Blur | 18px | 14px | 16px | 24px (Beat) | 18px | 20px |
| Chroma Split | 2.5px | 2.0px | 1.5px | 3.5px | 2.0px | 3.0px |
| Film Grain Intensity | 0.035 | 0.025 | 0.055 | 0.060 | 0.035 | 0.020 |
| Vignette Strength | 0.28 | 0.32 | 0.38 | 0.40 | 0.25 | 0.22 |

---

## 5. Modular File Structure

```text
src/visualizer/effects/cinemaFinishing/
├── finishingConfig.ts        # CinemaFinishingConfig interface + Style A–E preset matrix
├── shaders/
│   ├── directionalSweep.glsl # 1D horizontal motion blur + micro-chromatic split
│   ├── halationBloom.glsl    # Luminance threshold + separable dual-stage Gaussian bloom
│   └── grainVignette.glsl    # Deterministic hash13 luminance-aware grain + 16:9 vignette
├── PhraseSweepWrapper.tsx    # React/Remotion wrapper applying directional blur to exiting lyric blocks
└── CinemaFinishingPass.tsx   # Master post-processing layer (WebGL2 canvas or CSS/SVG fallback)
```

---

## 6. Acceptance Criteria & Verification

- [ ] **Anti-Banding Verified:** Dark `#08090B`–`#111318` gradients show zero visible 8-bit color banding in the rendered H.264 MP4.
- [ ] **Clean Phrase Exits:** Completed 2–4 line lyric blocks clear horizontally with directional motion blur and subtle chromatic separation in 6–9 frames, without blurring the right-side symbolic object.
- [ ] **Controlled Halation:** Editorial serif typography exhibits a soft, photographic glow without washing out delicate serifs or Romanian diacritics (`ă`, `â`, `î`, `ș`, `ț`).
- [ ] **100% Frame Determinism:** Rendering identical frame indices across parallel Remotion workers produces bit-for-bit identical film grain and sweep states.
- [ ] **Strict 16:9 Parity:** Editor preview matches the final `1920×1080` (`30 fps`) MP4 render with zero network dependencies.

---

## Implementation notes (Claude, 13 Dec)

- **No WebGL, and no full-frame SVG filter chains.** The lyrics and the object are live DOM, which a WebGL pass can't sample. A first version ran halation and grain as one SVG filter (smoothstep table, blurs, `feComposite arithmetic`). It cost about 1.8 s a frame on the CPU: 411 s for an 8 s clip, against 43 s without it. So each pass now runs where it is cheap, with the same maths:
  - **Halation on the lyrics:** for off-white text on the dark scene, the luma mask is the text itself. The spec's 4 px core (pale silver, 0.18) and 22 px wide glow (tint, 0.08) are two text glows.
  - **Halation on the object:** the object is a still image. Its highlights (smoothstep(0.72, 0.92, luma) × colour, core plus wide blur, tinted) are baked once in TS at quarter resolution and laid over it additively.
  - **Breathing:** both halation layers breathe ±10% with the vocals.
  - **Grain:** a hash13 noise tile at a new offset every frame, as two blend layers. Overlay at the full intensity carries the midtone weight: it is zero at pure black and white, peaks in the middle, and approximates the bell curve. A normal layer at 25% of the intensity is the floor that dithers the dark gradient.
  - **Vignette:** a radial-gradient overlay, its stops sampled from 1 − s·smoothstep(0.65, 1.35, d).
  - **Phrase sweep:** an SVG blur plus a chromatic split on the exiting block only (the spec's DOM fallback).
  The `.glsl` reference shaders are not added, because nothing would run them.
- **Preset mapping onto the generated-visualizer tree:**
  - rain draft: Style A;
  - CD draft: Style D (no baked object glow on the CD case);
  - otherwise: Editorial.
- **The halation tint** is the draft's neon when its accent is neon. On off-white drafts it is always the editorial silver, because those drafts are "no colour".
- **Vocal RMS** isn't in `project.json`, so the bloom breathes on the smoothed sung-word envelope from the captions instead.
- **Exit duration:** the existing block wipe, 0.25 s (7.5 frames, inside 6–9).
- **The fBm drift** is a baked fBm haze, faint (8%) and slow (2.5 px/s), masked to the object zone.
- **Verified (8 s renders):**
  - rain draft 44 s and dry draft 11 s, the same as without finishing;
  - two renders of the rain draft are bit-identical (frame md5 over 240 frames);
  - the stretched dark gradient shows grain instead of contour steps;
  - phrase exits clear in about 6 frames with horizontal blur;
  - the serif and `ă` stay crisp.
