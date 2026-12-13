import { describe, expect, it } from "vitest";
import { fbmBytes, grainOffset, noiseTileBytes } from "./noise";

describe("pre-built noise (cheap per frame, deterministic)", () => {
  it("grain tile: grey, uniform-ish over [0, 1], identical for the same seed", () => {
    const a = noiseTileBytes(64, 3), b = noiseTileBytes(64, 3);
    expect(a).toEqual(b);
    expect(a.length).toBe(64 * 64 * 4);
    let sum = 0, lo = 255, hi = 0;
    for (let i = 0; i < a.length; i += 4) {
      expect(a[i]).toBe(a[i + 1]);
      expect(a[i]).toBe(a[i + 2]);
      expect(a[i + 3]).toBe(255);
      sum += a[i]; lo = Math.min(lo, a[i]); hi = Math.max(hi, a[i]);
    }
    expect(sum / (64 * 64) / 255).toBeCloseTo(0.5, 1);
    expect(lo).toBeLessThan(10);
    expect(hi).toBeGreaterThan(245);
  });
  it("per-frame tile offset is a pure function of the frame, and changes every frame", () => {
    expect(grainOffset(12, 256)).toEqual(grainOffset(12, 256));
    expect(grainOffset(12, 256)).not.toEqual(grainOffset(13, 256));
    const [x, y] = grainOffset(99, 256);
    expect(x).toBeGreaterThanOrEqual(0); expect(x).toBeLessThan(256);
    expect(y).toBeGreaterThanOrEqual(0); expect(y).toBeLessThan(256);
  });
  it("fBm haze: smooth (neighbours close), deterministic", () => {
    const f = fbmBytes(80, 40, 5);
    expect(f).toEqual(fbmBytes(80, 40, 5));
    let maxStep = 0;
    for (let x = 1; x < 80; x++) maxStep = Math.max(maxStep, Math.abs(f[(20 * 80 + x) * 4] - f[(20 * 80 + x - 1) * 4]));
    expect(maxStep).toBeLessThan(40);
  });
});
