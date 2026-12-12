// Raindrops in front of the composition: seeded and deterministic (preview and MP4 match frame for frame).
// Condensation beads stay put; streaks fall. Kept sparse so lyrics stay readable.

export interface Bead {
  x: number; // 0-1 of width
  y: number; // 0-1 of height
  r: number; // radius, fraction of width
  a: number; // opacity
}

export interface Streak {
  x: number;
  y0: number; // start, 0-1 of height
  len: number; // fraction of height
  speed: number; // heights per second
  a: number;
}

function rng(seed: number) {
  let s = seed >>> 0 || 1;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Beads and streaks for a rain amount (0-1). Never more than ~90 beads and 24 streaks. */
export function makeRain(seed: number, amount: number): { beads: Bead[]; streaks: Streak[] } {
  const r = rng(seed * 7919 + 17);
  const a = Math.max(0, Math.min(1, amount));
  const beads: Bead[] = Array.from({ length: Math.round(90 * a) }, () => ({
    x: r(), y: r(), r: 0.003 + r() * r() * 0.016, a: 0.3 + r() * 0.5,
  }));
  const streaks: Streak[] = Array.from({ length: Math.round(24 * a) }, () => ({
    x: r(), y0: r(), len: 0.03 + r() * 0.07, speed: 0.35 + r() * 0.6, a: 0.12 + r() * 0.25,
  }));
  return { beads, streaks };
}

/** Where a streak's top is at time t (wraps around the frame). */
export function streakY(s: Streak, t: number): number {
  const y = (s.y0 + s.speed * t) % (1 + s.len);
  return y - s.len;
}
