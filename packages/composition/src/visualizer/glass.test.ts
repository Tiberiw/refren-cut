import { describe, expect, it } from "vitest";
import { accentIndex, ambientMotion, bokeh, downbeatGlow, dust, fragmentAlpha, FADE_IN_S, fragmentStarts,
         scratches, TRAVEL } from "./glass";

describe("fast fade-in with a small travel", () => {
  it("each fragment fades in over ~0.12 s and slides a few pixels into place", () => {
    expect(FADE_IN_S).toBeLessThanOrEqual(0.15);
    expect(fragmentAlpha(1.0, 1.0)).toBe(0);
    expect(fragmentAlpha(1.0 + FADE_IN_S / 2, 1.0)).toBeCloseTo(0.5, 1);
    expect(fragmentAlpha(2, 1.0)).toBe(1);
    expect(TRAVEL).toBeLessThanOrEqual(0.012);
  });
  it("fragment start times follow the sung word", () => {
    const f = fragmentStarts({ w: "ștergi", start: 1, end: 1.6 });
    expect(f[0].at).toBe(1);
    expect(f[f.length - 1].chars).toBe(6);
    expect(fragmentStarts({ w: "de", start: 2, end: 2.1 })).toEqual([{ chars: 2, at: 2 }]);
  });
});

describe("object: slow ambient motion only (tasks/visualizer.md)", () => {
  it("breathes between 1.0 and 1.035 over a 9 s cycle and drifts ±3 px (tasks/visual-remediation-2.md)", () => {
    let lo = 9, hi = 0, dyMax = 0;
    for (let t = 0; t < 30; t += 0.1) {
      const m = ambientMotion(t);
      expect(m.scale).toBeGreaterThanOrEqual(1 - 1e-9);
      expect(m.scale).toBeLessThanOrEqual(1.035 + 1e-9);
      expect(Math.abs(m.dyPx)).toBeLessThanOrEqual(3 + 1e-9);
      lo = Math.min(lo, m.scale); hi = Math.max(hi, m.scale); dyMax = Math.max(dyMax, Math.abs(m.dyPx));
    }
    expect(hi - lo).toBeGreaterThan(0.034); // the whole range is used: visible, not frozen
    expect(dyMax).toBeGreaterThan(2.9);
    expect(Math.abs(ambientMotion(0).scale - ambientMotion(9).scale)).toBeLessThan(1e-9); // 9 s period
    expect(ambientMotion(4.5).scale).toBeCloseTo(1.035, 6);
  });
  it("a soft glow on downbeats, gone between them", () => {
    expect(downbeatGlow([2], 2)).toBeCloseTo(1);
    expect(downbeatGlow([2], 3)).toBe(0);
  });
});

describe("texture instead of rain: grain, scratches, dust, bokeh at 10-20% opacity", () => {
  it("scratches are faint, vertical and change from frame to frame", () => {
    const a = scratches(3, 10), b = scratches(3, 11);
    expect(a).not.toEqual(b);
    for (const s of [...a, ...b]) { expect(s.a).toBeGreaterThanOrEqual(0.1); expect(s.a).toBeLessThanOrEqual(0.2); }
    expect(a.length).toBeLessThanOrEqual(3);
  });
  it("bokeh drifts slowly and stays faint", () => {
    for (const p of bokeh(4, 5)) { expect(p.a).toBeGreaterThanOrEqual(0.1); expect(p.a).toBeLessThanOrEqual(0.2); }
    expect(bokeh(4, 5)).toEqual(bokeh(4, 5));
  });
  it("dust is sparse and falls", () => {
    expect(dust(2, 0).length).toBeLessThanOrEqual(30);
    for (const p of dust(2, 3)) { expect(p.a).toBeGreaterThanOrEqual(0.1); expect(p.a).toBeLessThanOrEqual(0.2); }
  });
});

describe("accent", () => {
  it("accents at most one word per phrase", () => {
    expect(accentIndex(["poți", "să", "mă", "ștergi", "din", "trecut"])).toBe(3);
    expect(accentIndex(["și", "eu", "de", "la"])).toBe(-1);
  });
});
