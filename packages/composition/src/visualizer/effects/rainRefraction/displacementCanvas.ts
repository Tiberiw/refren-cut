// The RGB displacement map (tasks/rain-refraction.md §3.2): neutral 128 on dry glass; inside a teardrop, red
// encodes the horizontal slope (left edge > 128, right < 128) and green the vertical slope (top > 128,
// bottom < 128, centred slightly low: a heavier bottom lobe). Pure: builds an RGBA buffer, no DOM.
import type { RainState, Teardrop } from "./dropletEngine";

const CENTRE_OF_MASS = 0.15; // the neutral line sits a little below the middle of the drop

/** Half-width of the teardrop at height v (v from -1 top to 1 bottom): a tapered top, a full bottom lobe. */
function halfWidth(v: number): number {
  const round = Math.sqrt(Math.max(0, 1 - v * v));
  return v < 0 ? round * (0.45 + 0.55 * (1 + v)) : round;
}

/** Surface slope of a teardrop at local (u, v) in [-1, 1]. */
export function teardropSlope(u: number, v: number): { dx: number; dy: number; inside: boolean } {
  const hw = halfWidth(v);
  if (Math.abs(v) > 1 || hw <= 0 || Math.abs(u) > hw) return { dx: 0, dy: 0, inside: false };
  const un = u / hw;
  const edge = Math.sqrt(Math.max(0, 1 - un * un)); // softens towards the rim
  return { dx: -un * (0.55 + 0.45 * edge), dy: -(v - CENTRE_OF_MASS) * 0.9, inside: true };
}

export function encode(dx: number, dy: number, strength: number): [number, number] {
  const c = (x: number) => Math.max(-1, Math.min(1, x));
  return [Math.round(128 + c(dx * strength) * 127), Math.round(128 + c(dy * strength) * 127)];
}

function stamp(buf: Uint8ClampedArray, mw: number, mh: number, d: Teardrop, k: number): void {
  const cx = d.x * mw, cy = d.y * mh, hw = (d.w * k) / 2, hh = (d.h * k) / 2;
  if (hw < 0.5 || hh < 0.5) return;
  const x0 = Math.max(0, Math.floor(cx - hw)), x1 = Math.min(mw - 1, Math.ceil(cx + hw));
  const y0 = Math.max(0, Math.floor(cy - hh)), y1 = Math.min(mh - 1, Math.ceil(cy + hh));
  for (let y = y0; y <= y1; y++) {
    const v = (y + 0.5 - cy) / hh;
    for (let x = x0; x <= x1; x++) {
      const s = teardropSlope((x + 0.5 - cx) / hw, v);
      if (!s.inside) continue;
      const [r, g] = encode(s.dx, s.dy, d.strength);
      const i = (y * mw + x) * 4;
      buf[i] = r;
      buf[i + 1] = g;
    }
  }
}

/** The whole map for one frame: mw×mh RGBA (alpha 255), `refWidth` is the frame width the drop sizes are for. */
export function buildDisplacement(mw: number, mh: number, state: RainState, refWidth: number): Uint8ClampedArray<ArrayBuffer> {
  const buf = new Uint8ClampedArray(new ArrayBuffer(mw * mh * 4));
  for (let i = 0; i < buf.length; i += 4) {
    buf[i] = 128; buf[i + 1] = 128; buf[i + 2] = 128; buf[i + 3] = 255;
  }
  const k = mw / refWidth;
  for (const d of state.micro) stamp(buf, mw, mh, d, k);
  for (const d of state.beads) stamp(buf, mw, mh, d, k);
  for (const d of state.drops) stamp(buf, mw, mh, d, k);
  return buf;
}
