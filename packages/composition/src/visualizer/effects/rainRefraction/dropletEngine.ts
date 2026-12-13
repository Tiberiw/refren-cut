// Seeded, deterministic teardrop state as a pure function of (seed, t) (tasks/rain-refraction.md §3.1).
// Remotion renders frames in parallel: no Math.random, no Date.now, no animation frames.
import type { RainPreset } from "./rainPresets";

export interface Teardrop {
  id: number;
  x: number; // centre, fraction of the width
  y: number; // centre, fraction of the height
  w: number; // width, px at 1920 wide
  h: number; // height, px (1.4-1.7 × w for primary drops)
  strength: number; // displacement multiplier 0-1
  moving: boolean;
}
export interface Bead extends Teardrop { of: number } // a trail micro-bead left by drop `of`
export interface RainState { drops: Teardrop[]; beads: Bead[]; micro: Teardrop[] }

/** mulberry32 */
export function rng(seed: number): () => number {
  let s = seed >>> 0 || 1;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const SPAN = 1.3; // a sliding drop travels from -0.15 to 1.15 of the height, then starts again elsewhere
const TRAIL = 6;
const TRAIL_DT = 0.18;

export function rainState(seed: number, t: number, p: RainPreset): RainState {
  const r = rng(seed * 2654435761 + 17);
  const inZone = (x: number) => x >= p.lyricZone[0] && x <= p.lyricZone[1];
  const drops: Teardrop[] = [];
  const beads: Bead[] = [];
  for (let i = 0; i < p.primary; i++) {
    let x = r();
    const keep = r();
    const w = p.size[0] + r() * (p.size[1] - p.size[0]);
    const aspect = 1.4 + r() * 0.3;
    const moving = r() < p.movingShare;
    const base = 0.7 + 0.3 * r();
    const y0 = r(), v = p.slideV * (0.6 + 0.8 * r()), om = p.slideW * (0.8 + 0.4 * r()), ph = r() * 2 * Math.PI;
    if (inZone(x) && keep > p.lyricDensity) continue; // 50-65% fewer drops over the lyrics
    const yAt = (tt: number) => {
      // stick-and-slip: y0 + v·t + A·sin(ωt + φ), with A·ω < v so the drop never climbs
      const A = (0.8 * v) / om;
      return y0 + v * tt + A * Math.sin(om * tt + ph);
    };
    let y = y0;
    if (moving) {
      const raw = yAt(t) + 0.15;
      const cycle = Math.floor(raw / SPAN);
      y = (raw % SPAN) - 0.15;
      if (cycle > 0) x = rng(seed * 977 + i * 31 + cycle)(); // a new drop starts elsewhere
      for (let k = 1; k <= TRAIL; k++) {
        const yb = yAt(t - k * TRAIL_DT) + 0.15;
        if (Math.floor(yb / SPAN) !== cycle) break;
        beads.push({ id: i * 100 + k, of: i, x: x + 0.0015 * Math.sin(k * 2.3 + i), y: (yb % SPAN) - 0.15,
                     w: Math.max(2, w * 0.16 * (1 - k / 8)), h: Math.max(2, w * 0.18 * (1 - k / 8)),
                     strength: 0.4 * base * (1 - k / (TRAIL + 1)), moving: false });
      }
    }
    const strength = base * (inZone(x) ? p.lyricStrength : 1);
    drops.push({ id: i, x, y, w, h: w * aspect, strength, moving });
  }
  const m = rng(seed * 40503 + 5);
  const micro: Teardrop[] = Array.from({ length: p.micro }, (_, i) => {
    const w = 2 + m() * 3;
    return { id: 10000 + i, x: m(), y: m(), w, h: w * 1.1, strength: 0.12 + m() * 0.1, moving: false };
  });
  return { drops, beads: beads.filter((b) => b.y < (drops.find((d) => d.id === b.of)?.y ?? 2)), micro };
}

/** Drops under this radius (px at 1920 wide) sit "behind" the glass: blurred for depth of field
 *  (tasks/visual-remediation-2.md). */
export const FAR_RADIUS_PX = 6;

/** Splits the drops by depth: small drops and every trail bead are far (soft), larger drops are near (crisp). */
export function splitByDepth(st: Pick<RainState, "drops" | "beads">): { near: Teardrop[]; far: Teardrop[] } {
  const near: Teardrop[] = [], far: Teardrop[] = [];
  for (const d of st.drops) (d.w / 2 >= FAR_RADIUS_PX ? near : far).push(d);
  far.push(...st.beads);
  return { near, far };
}

/** How strongly each part of a drop is painted (alpha, 0-1) for a drop of the given strength, the way water on a
 *  window looks against a dark scene: a small catch-light, a bright crescent inside the bottom edge (the drop's lens
 *  flips the light from above), a dark outline and a nearly clear body. No white outline: that reads as a soap bubble
 *  (user, 13 Dec). */
export function dropPaint(strength: number): { glint: number; crescent: number; edge: number; body: number } {
  const s = Math.max(0, Math.min(1, strength));
  return { glint: 0.55 + 0.3 * s, crescent: 0.18 + 0.12 * s, edge: 0.3 + 0.15 * s, body: 0.02 + 0.02 * s };
}
