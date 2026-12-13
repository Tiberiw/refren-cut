// The cinema finishing pipeline's contract and maths (tasks/cinema-finishing.md). Pure: everything here is a function
// of the config, the frame time and the project's caption timing.
import type { CaptionLine, Visual } from "../../../types";

export interface CinemaFinishingConfig {
  halation: { enabled: boolean; threshold: number; coreIntensity: number; wideIntensity: number; tintHex: string;
              rmsModulation: number };
  phraseSweep: { durationFrames: number; maxBlurPx: number; translateXPx: number; chromaSplitPx: number };
  grain: { enabled: boolean; intensity: number; monochrome: boolean };
  vignette: { enabled: boolean; strength: number };
}

type Row = [core: number, wide: number, tint: string, blur: number, chroma: number, grain: number, vignette: number];
const MATRIX: Record<"editorial" | "A" | "B" | "C" | "D" | "E", Row> = {
  editorial: [0.18, 0.08, "#EEF3FF", 18, 2.5, 0.035, 0.28],
  A: [0.26, 0.14, "#38B6FF", 14, 2.0, 0.025, 0.32],
  B: [0.15, 0.07, "#F5EFE6", 16, 1.5, 0.055, 0.38],
  C: [0.10, 0.04, "#FFFFFF", 24, 3.5, 0.060, 0.40],
  D: [0.16, 0.08, "#FFE8E8", 18, 2.0, 0.035, 0.25],
  E: [0.30, 0.16, "#FFFFFF", 20, 3.0, 0.020, 0.22], // tint: dynamic (the word's hue) where a draft has one
};

function config([core, wide, tint, blur, chroma, grain, vignette]: Row): CinemaFinishingConfig {
  return {
    halation: { enabled: true, threshold: 0.78, coreIntensity: core, wideIntensity: wide, tintHex: tint, rmsModulation: 0.1 },
    phraseSweep: { durationFrames: 8, maxBlurPx: blur, translateXPx: -48, chromaSplitPx: chroma },
    grain: { enabled: true, intensity: grain, monochrome: true },
    vignette: { enabled: true, strength: vignette },
  };
}

export const FINISHING = Object.fromEntries(
  Object.entries(MATRIX).map(([k, row]) => [k, config(row)]),
) as Record<keyof typeof MATRIX, CinemaFinishingConfig>;

/** The generated visualizer's tree onto the matrix: rain -> A, cd -> D, otherwise editorial. The halation tint is
 *  the draft's neon on neon drafts; off-white drafts stay "no colour" (editorial silver). */
export function finishingFor(v: Pick<Visual, "weather" | "object" | "accent_style" | "neon">): CinemaFinishingConfig {
  const base = v.weather === "rain" ? FINISHING.A : v.object === "cd" ? FINISHING.D : FINISHING.editorial;
  const tint = v.accent_style === "neon" && v.neon ? v.neon : FINISHING.editorial.halation.tintHex;
  // the visualizer's grain stays in 0.03-0.04 (tasks/visual-remediation-2.md)
  const grain = { ...base.grain, intensity: Math.min(0.04, Math.max(0.03, base.grain.intensity)) };
  return { ...base, halation: { ...base.halation, tintHex: tint }, grain };
}

export function smoothstep(a: number, b: number, x: number): number {
  const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

/** Exit of a lyric block at wipe progress t in [0, 1] (§3.1): p = t³. */
export function phraseSweep(t: number, c: CinemaFinishingConfig["phraseSweep"]) {
  if (t <= 0) return { dxPx: 0, blurPx: 0, chromaPx: 0, opacity: 1 };
  const p = Math.min(1, t) ** 3;
  const v = Math.sin(Math.PI * p); // velocity: peaks mid-sweep, zero at rest
  return { dxPx: c.translateXPx * p, blurPx: c.maxBlurPx * v, chromaPx: c.chromaSplitPx * v, opacity: 1 - p ** 1.5 };
}

/** Pass C as two blend layers of a per-frame noise tile: overlay (its weight is 2·min(L, 1-L): zero at pure black
 *  and white, peak in the midtones; the spec's 4L(1-L) bell, approximately) plus a faint normal layer, the spec's
 *  25% floor that dithers the dark gradient against 8-bit banding. */
export function grainLayers(g: CinemaFinishingConfig["grain"]): { overlayOpacity: number; floorOpacity: number } {
  return g.enabled ? { overlayOpacity: g.intensity, floorOpacity: 0.25 * g.intensity } : { overlayOpacity: 0, floorOpacity: 0 };
}

const SILVER: [number, number, number] = [0.95, 0.97, 1.0];
const breatheOf = (h: CinemaFinishingConfig["halation"], energy: number) => 1 + h.rmsModulation * (2 * energy - 1);
const rgba = (c: [number, number, number], a: number) =>
  `rgba(${c.map((x) => Math.round(x * 255)).join(", ")}, ${a.toFixed(3)})`;

/** Halation on the lyrics. For off-white text on the dark scene the luma mask is the text itself, so the spec's
 *  blurred highlights are exactly two text glows: a 4 px pale-silver core and a 22 px tinted wide spread. */
export function halationShadow(h: CinemaFinishingConfig["halation"], energy: number, k: number): string {
  if (!h.enabled) return "none";
  const b = breatheOf(h, energy);
  return `0 0 ${4 * k}px ${rgba(SILVER, h.coreIntensity * b)}, 0 0 ${22 * k}px ${rgba(hexToRgb(h.tintHex), h.wideIntensity * b)}`;
}

/** Gaussian blur (3 box passes) of one float channel plane, in place. */
function blurPlane(src: Float32Array, w: number, h: number, sigma: number): Float32Array {
  if (sigma <= 0) return src;
  const r = Math.max(1, Math.round((Math.sqrt((12 * sigma * sigma) / 3 + 1) - 1) / 2));
  let a = src, b = new Float32Array(src.length);
  for (let pass = 0; pass < 3; pass++) {
    for (let y = 0; y < h; y++) { // horizontal
      let acc = 0;
      for (let x = -r; x <= r; x++) acc += a[y * w + Math.min(w - 1, Math.max(0, x))];
      for (let x = 0; x < w; x++) {
        b[y * w + x] = acc / (2 * r + 1);
        acc += a[y * w + Math.min(w - 1, x + r + 1)] - a[y * w + Math.max(0, x - r)];
      }
    }
    for (let x = 0; x < w; x++) { // vertical
      let acc = 0;
      for (let y = -r; y <= r; y++) acc += b[Math.min(h - 1, Math.max(0, y)) * w + x];
      for (let y = 0; y < h; y++) {
        a[y * w + x] = acc / (2 * r + 1);
        acc += b[Math.min(h - 1, y + r + 1) * w + x] - b[Math.max(0, y - r) * w + x];
      }
    }
  }
  return a;
}

/** Halation on a still image (the object), baked once: smoothstep(0.72, 0.92, luma) highlights, a 4 px core
 *  (silver) and a 22 px wide glow (tint), added; `scale` = this image's pixels per frame pixel. RGBA out, to be
 *  laid over the image additively (black = no glow). */
export function highlightBytes(img: Uint8ClampedArray, w: number, h: number, hal: CinemaFinishingConfig["halation"],
                               scale: number): Uint8ClampedArray<ArrayBuffer> {
  const n = w * h;
  const ch = [new Float32Array(n), new Float32Array(n), new Float32Array(n)];
  for (let i = 0; i < n; i++) {
    const r = img[i * 4] / 255, g = img[i * 4 + 1] / 255, b = img[i * 4 + 2] / 255;
    const m = smoothstep(0.72, 0.92, 0.2126 * r + 0.7152 * g + 0.0722 * b);
    ch[0][i] = r * m; ch[1][i] = g * m; ch[2][i] = b * m;
  }
  const tint = hexToRgb(hal.tintHex);
  const out = new Uint8ClampedArray(new ArrayBuffer(n * 4));
  const core = ch.map((c) => blurPlane(Float32Array.from(c), w, h, 4 * scale));
  const wide = ch.map((c) => blurPlane(Float32Array.from(c), w, h, 22 * scale));
  for (let i = 0; i < n; i++) {
    for (let c = 0; c < 3; c++)
      out[i * 4 + c] = 255 * (core[c][i] * SILVER[c] * hal.coreIntensity + wide[c][i] * tint[c] * hal.wideIntensity);
    out[i * 4 + 3] = 255;
  }
  return out;
}

/** Radial-gradient stops (px from the centre, black alpha) for colour × (1 - s·smoothstep(0.65, 1.35, dist)), dist in
 *  frame heights: the aspect-corrected 16:9 distance of the spec, as a circle. */
export function vignetteStops(strength: number, height: number, n = 15): { px: number; alpha: number }[] {
  return Array.from({ length: n }, (_, i) => {
    const d = 0.65 + (0.7 * i) / (n - 1);
    return { px: d * height, alpha: strength * smoothstep(0.65, 1.35, d) };
  });
}

export function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255) as [number, number, number];
}

const EASE_S = 0.12; // attack and release of the vocal envelope

/** Smoothed sung-word envelope 0-1 (the vocal energy the captions were timed to): drives the ±10% bloom breathing. */
export function vocalEnergy(captions: CaptionLine[], t: number): number {
  let e = 0;
  for (const line of captions)
    for (const w of line.words) {
      if (t < w.start - EASE_S || t > w.end + EASE_S) continue;
      const rise = smoothstep(w.start - EASE_S, w.start + EASE_S, t);
      const fall = 1 - smoothstep(w.end - EASE_S, w.end + EASE_S, t);
      e = Math.max(e, Math.min(rise, fall));
    }
  return e;
}
