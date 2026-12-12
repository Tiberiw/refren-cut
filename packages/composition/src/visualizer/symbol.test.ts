import { describe, expect, it } from "vitest";
import { defaultPlacement, lyricZoneFor, symbolBox, symbolMotion } from "./symbol";

describe("symbol placement", () => {
  it("beside: right zone 60-92% of the width, vertically centred", () => {
    for (const aspect of ["portrait", "square", "landscape"] as const) {
      const b = symbolBox("beside", aspect);
      expect(b.x).toBeGreaterThanOrEqual(0.6 - 1e-9);
      expect(b.x + b.w).toBeLessThanOrEqual(0.92 + 1e-9);
      expect(b.y + b.h / 2).toBeCloseTo(aspect === "portrait" ? 0.42 : 0.5, 1);
    }
  });
  it("beside: the lyrics move to the left and leave the right zone clear", () => {
    const z = lyricZoneFor("beside", { x: 0.08, w: 0.84, y: 0.4 });
    expect(z.x + z.w).toBeLessThanOrEqual(0.58 + 1e-9);
  });
  it("behind: centred, the lyrics keep their zone", () => {
    const b = symbolBox("behind", "portrait");
    expect(b.x + b.w / 2).toBeCloseTo(0.5);
    expect(lyricZoneFor("behind", { x: 0.08, w: 0.84, y: 0.4 })).toEqual({ x: 0.08, w: 0.84, y: 0.4 });
  });
  it("never reaches into the bottom 15% (caption-safe area)", () => {
    for (const p of ["beside", "behind"] as const)
      for (const a of ["portrait", "square", "landscape"] as const) {
        const b = symbolBox(p, a);
        expect(b.y + b.h).toBeLessThanOrEqual(0.85 + 1e-9);
      }
  });
  it("defaults: behind for portrait, beside for square and landscape", () => {
    expect(defaultPlacement("portrait")).toBe("behind");
    expect(defaultPlacement("square")).toBe("beside");
    expect(defaultPlacement("landscape")).toBe("beside");
  });
});

describe("symbol motion", () => {
  it("is slow and small: under 3% scale and 1% drift, smooth between frames", () => {
    for (let t = 0; t < 30; t += 0.5) {
      const m = symbolMotion(t);
      expect(Math.abs(m.scale - 1)).toBeLessThan(0.03);
      expect(Math.abs(m.dy)).toBeLessThan(0.01);
      const n = symbolMotion(t + 1 / 30);
      expect(Math.abs(n.scale - m.scale)).toBeLessThan(0.001);
    }
  });
});
