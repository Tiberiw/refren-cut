// Motion and weather maths for the generated 16:9 visualizer (docs/superpowers/specs/2026-12-13-visualizer-
// variants-design.md). Pure, seeded functions: preview and MP4 match frame for frame.
import type { Word } from "../types";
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

/** The object floats: a slow bob and a slower sideways drift (fractions of the frame), a faint breath. */
export function floatMotion(t: number): { dx: number; dy: number; scale: number } {
  return {
    dy: 0.009 * Math.sin((2 * Math.PI * t) / 6),
    dx: 0.006 * Math.sin((2 * Math.PI * t) / 17 + 0.7),
    scale: 1.02 + 0.008 * Math.sin((2 * Math.PI * t) / 9),
  };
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

export interface Drop { x: number; y: number; r: number } // r: radius as a fraction of the frame width

/** Drops sitting on the glass, each a small lens: mostly tiny, a few big ones. */
export function lensDrops(seed: number): Drop[] {
  const r = rng(seed + 11);
  return Array.from({ length: 48 }, () => ({ x: r(), y: r() * 0.95, r: 0.0022 + r() ** 4 * 0.013 }));
}

export interface Racer extends Drop { trail: Drop[] }

const RACE_EVERY = 3.2; // a big drop starts running about this often
const RACE_S = 2.2; // and takes this long down the glass

/** Big drops that run down the glass now and then, leaving a trail of tiny drops behind them. */
export function racers(seed: number, t: number): Racer[] {
  const out: Racer[] = [];
  const first = Math.max(0, Math.floor((t - RACE_S) / RACE_EVERY));
  for (let k = first; k <= Math.floor(t / RACE_EVERY); k++) {
    const r = rng(seed * 31 + k * 7 + 3);
    const t0 = k * RACE_EVERY + r() * 1.2;
    const age = t - t0;
    if (age < 0 || age > RACE_S) continue;
    const x0 = 0.08 + r() * 0.84, y0 = r() * 0.3, size = 0.009 + r() * 0.006;
    const y = y0 + 0.75 * (age / RACE_S) ** 1.4; // speeds up as it gathers water
    const wobble = (u: number) => 0.004 * Math.sin(u * 18 + k);
    const trail: Drop[] = Array.from({ length: 6 }, (_, i) => {
      const u = (i + 1) / 7;
      const yy = y0 + (y - y0) * (1 - u);
      return { x: x0 + wobble(yy), y: Math.min(yy, y - size * 1.5), r: size * 0.25 * (1 - u * 0.5) };
    }).filter((d) => d.y < y);
    out.push({ x: x0 + wobble(y), y, r: size, trail });
  }
  return out;
}

export interface Splash { x: number; y: number; age: number } // age 0 → 1 as the ripple spreads and fades

const SPLASH_SLOT = 0.09;
const SPLASH_S = 0.55;

/** Drops hitting the reflective floor (70-100% of the height): a splash and a widening ripple. */
export function splashes(seed: number, t: number): Splash[] {
  const out: Splash[] = [];
  for (let k = Math.floor((t - SPLASH_S) / SPLASH_SLOT); k <= Math.floor(t / SPLASH_SLOT); k++) {
    if (k < 0) continue;
    const r = rng(seed * 17 + k);
    const t0 = k * SPLASH_SLOT;
    const age = (t - t0) / SPLASH_S;
    if (age < 0 || age > 1) continue;
    out.push({ x: r(), y: 0.74 + r() * 0.24, age });
  }
  return out;
}

export interface Mote { x: number; y: number; r: number; a: number }

/** Dust falling slowly (never rising), with a slight sway; wraps top to bottom. */
export function dust(seed: number, t: number): Mote[] {
  const r = rng(seed + 401);
  return Array.from({ length: 70 }, (_, i) => {
    const x0 = r(), y0 = r(), speed = 0.012 + r() * 0.025, size = 0.0008 + r() * 0.0022, a = 0.25 + r() * 0.5;
    return { x: (x0 + 0.01 * Math.sin(t * 0.6 + i) + 1) % 1, y: (y0 + speed * t) % 1, r: size, a };
  });
}
