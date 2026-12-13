// Motion and weather maths for the generated 16:9 visualizer (docs/superpowers/specs/2026-12-13-visualizer-
// variants-design.md). Pure, seeded functions: preview and MP4 match frame for frame.
import type { Word } from "../types";
import { impactWords } from "./lyrics";
import { FRAGMENT } from "./reveal";

export const FADE_IN_S = 0.12; // each revealed fragment fades in this fast…
export const TRAVEL = 0.008; // …and slides this far into place (fraction of the frame height): low motion

/** When each fragment of a word appears: {chars shown from then on, time}. Mirrors revealChars. */
export function fragmentStarts(w: Word): { chars: number; at: number }[] {
  const n = Array.from(w.w).length;
  if (n <= FRAGMENT) return [{ chars: n, at: w.start }];
  const pieces = Math.ceil(n / FRAGMENT);
  const dur = Math.max(0.12, w.end - w.start);
  return Array.from({ length: pieces }, (_, k) => ({ chars: Math.min(n, (k + 1) * FRAGMENT), at: w.start + (k * dur) / pieces }));
}

export function fragmentAlpha(t: number, at: number): number {
  return Math.max(0, Math.min(1, (t - at) / FADE_IN_S));
}

/** Slow ambient motion only (tasks/visualizer.md): a 1.0 → 1.03 breath over ~9 s and a ±2 px vertical drift. */
export function ambientMotion(t: number): { scale: number; dyPx: number } {
  // tasks/visual-remediation-2.md: breathe 1.0 -> 1.035 and drift ±3 px on one 9 s sine cycle
  const a = (2 * Math.PI * t) / 9;
  return { scale: 1 + 0.0175 * (1 - Math.cos(a)), dyPx: 3 * Math.sin(a) };
}

const GLOW_S = 0.5;

/** Light glowing from the object on downbeats: 1 on the downbeat, easing out over GLOW_S. */
export function downbeatGlow(downbeats: number[], t: number): number {
  let g = 0;
  for (const d of downbeats) {
    const x = t - d;
    if (x >= 0 && x <= GLOW_S) g = Math.max(g, (1 - x / GLOW_S) ** 2);
  }
  return g;
}

function rng(seed: number) {
  let s = (seed * 2654435761) >>> 0 || 1;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface Mote { x: number; y: number; r: number; a: number }

/** Sparse dust falling slowly, with a slight sway; wraps top to bottom. Faint (10-20% opacity). */
export function dust(seed: number, t: number): Mote[] {
  const r = rng(seed + 401);
  return Array.from({ length: 26 }, (_, i) => {
    const x0 = r(), y0 = r(), speed = 0.01 + r() * 0.02, size = 0.0008 + r() * 0.0018, a = 0.1 + r() * 0.1;
    return { x: (x0 + 0.01 * Math.sin(t * 0.6 + i) + 1) % 1, y: (y0 + speed * t) % 1, r: size, a };
  });
}

/** Soft out-of-focus bokeh drifting slowly. Faint (10-20% opacity), large and blurred, never a crisp pattern. */
export function bokeh(seed: number, t: number): Mote[] {
  const r = rng(seed + 907);
  return Array.from({ length: 9 }, () => {
    const x0 = r(), y0 = r(), vx = (r() - 0.5) * 0.004, vy = -0.002 - r() * 0.003, size = 0.02 + r() * 0.04;
    return { x: (x0 + vx * t + 1) % 1, y: (y0 + vy * t + 1) % 1, r: size, a: 0.1 + r() * 0.1 };
  });
}


/** Faint vertical film scratches, a new set every frame (0-3 at a time). */


/** At most one emotional peak word per phrase: the index of its accented word, or -1. */
export function accentIndex(words: string[]): number {
  return impactWords(words).indexOf(true);
}

/** The floor: the faint reflection mirrors the scene across this line (fraction of the height). */
export const REFLECT_AT = 0.8;
/** The lyric block's bottom edge: standing on the floor, just above the mirror line, so the words reflect too. */
export const LYRIC_FLOOR = 0.78;
/** Where a point at height y lands in the reflection. */
export function mirrorY(y: number, axis = REFLECT_AT): number {
  return 2 * axis - y;
}
