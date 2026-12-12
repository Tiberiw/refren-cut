import { describe, expect, it } from "vitest";
import { downbeatGlow, dust, floatMotion, fragmentAlpha, FADE_IN_S, fragmentStarts, lensDrops, racers, splashes, TRAVEL } from "./glass";

describe("fast fade-in with a small travel", () => {
  it("each fragment fades in over ~0.12 s and slides a few pixels into place", () => {
    expect(FADE_IN_S).toBeLessThanOrEqual(0.15);
    expect(fragmentAlpha(1.0, 1.0)).toBe(0);
    expect(fragmentAlpha(1.0 + FADE_IN_S / 2, 1.0)).toBeCloseTo(0.5, 1);
    expect(fragmentAlpha(2, 1.0)).toBe(1);
    expect(TRAVEL).toBeLessThanOrEqual(0.012); // low motion: about 1% of the frame height
  });
  it("fragment start times follow the sung word", () => {
    const f = fragmentStarts({ w: "ștergi", start: 1, end: 1.6 });
    expect(f[0].at).toBe(1);
    expect(f[f.length - 1].chars).toBe(6);
    expect(f.every((x, i) => i === 0 || x.at > f[i - 1].at)).toBe(true);
    expect(fragmentStarts({ w: "de", start: 2, end: 2.1 })).toEqual([{ chars: 2, at: 2 }]);
  });
});

describe("object motion and glow", () => {
  it("floats gently: small bob and drift, smooth", () => {
    for (let t = 0; t < 20; t += 0.25) {
      const m = floatMotion(t);
      expect(Math.abs(m.dy)).toBeLessThan(0.012);
      expect(Math.abs(m.dx)).toBeLessThan(0.01);
    }
  });
  it("glows strongly right on a downbeat, then fades", () => {
    const d = [2, 4];
    expect(downbeatGlow(d, 2)).toBeCloseTo(1);
    expect(downbeatGlow(d, 2.25)).toBeLessThan(1);
    expect(downbeatGlow(d, 2.25)).toBeGreaterThan(0);
    expect(downbeatGlow(d, 3.5)).toBe(0);
  });
});

describe("rain on glass", () => {
  it("lens drops are seeded, sized like real drops and inside the frame", () => {
    const a = lensDrops(7);
    expect(a).toEqual(lensDrops(7));
    expect(a.length).toBeGreaterThanOrEqual(25);
    for (const d of a) {
      expect(d.x).toBeGreaterThanOrEqual(0); expect(d.x).toBeLessThanOrEqual(1);
      expect(d.r).toBeGreaterThan(0.002); expect(d.r).toBeLessThan(0.03);
    }
  });
  it("racing drops run down now and then, with a trail behind them", () => {
    const at = (t: number) => racers(3, t);
    const seen = [0, 2, 4, 6, 8, 10, 12].map((t) => at(t).length);
    expect(Math.max(...seen)).toBeGreaterThan(0); // some appear
    expect(Math.min(...seen)).toBeLessThan(Math.max(...seen)); // not always the same
    const r = [5, 7, 9, 11].flatMap((t) => at(t))[0];
    expect(r.trail.length).toBeGreaterThan(0);
    expect(r.trail.every((p) => p.y < r.y)).toBe(true); // the trail stays above the moving drop
  });
  it("drops splash on the floor band (70-100% height) and ripple out", () => {
    const s = splashes(5, 3.3);
    expect(s.length).toBeGreaterThan(0);
    for (const x of s) {
      expect(x.y).toBeGreaterThanOrEqual(0.72); expect(x.y).toBeLessThanOrEqual(0.98);
      expect(x.age).toBeGreaterThanOrEqual(0); expect(x.age).toBeLessThanOrEqual(1);
    }
  });
});

describe("dust", () => {
  it("falls down slowly and wraps", () => {
    const a = dust(2, 0), b = dust(2, 1);
    expect(b[0].y).toBeGreaterThan(a[0].y - 1e-9 > 0.99 ? -1 : a[0].y);
    for (const p of dust(2, 30)) { expect(p.y).toBeGreaterThanOrEqual(0); expect(p.y).toBeLessThanOrEqual(1); }
  });
});
