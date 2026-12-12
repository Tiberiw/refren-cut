import { describe, expect, it } from "vitest";
import { crimsonWash, grainSeed, objectBox, reelAngle } from "./layers";
import { STYLES } from "./styles";

const ASPECTS = ["portrait", "square", "landscape"] as const;

describe("style zones (tasks/visualizer.md)", () => {
  it("B: lyrics 5-62% of the width and the film reel 62-98% in landscape", () => {
    const z = STYLES.B.zone.landscape;
    expect(z.x).toBeGreaterThanOrEqual(0.05 - 1e-9);
    expect(z.x + z.w).toBeLessThanOrEqual(0.62 + 1e-9);
    const b = objectBox(STYLES.B.layers.object!, "landscape");
    expect(b.x).toBeGreaterThanOrEqual(0.62 - 1e-9);
    expect(b.x + b.w).toBeLessThanOrEqual(0.98 + 1e-9);
  });
  it("C: lyrics in the middle/lower-middle band, 45-75% of the height", () => {
    for (const a of ASPECTS) {
      const y = STYLES.C.zone[a].y;
      expect(y).toBeGreaterThanOrEqual(0.45);
      expect(y).toBeLessThanOrEqual(0.75);
    }
  });
  it("D: lyrics 8-58% of the width and the jewel case 62-96% in landscape", () => {
    const z = STYLES.D.zone.landscape;
    expect(z.x).toBeGreaterThanOrEqual(0.08 - 1e-9);
    expect(z.x + z.w).toBeLessThanOrEqual(0.58 + 1e-9);
    const b = objectBox(STYLES.D.layers.object!, "landscape");
    expect(b.x).toBeGreaterThanOrEqual(0.62 - 1e-9);
    expect(b.x + b.w).toBeLessThanOrEqual(0.96 + 1e-9);
  });
  it("objects never reach into the bottom 15% and stay inside the frame", () => {
    for (const kind of ["reel", "case"] as const)
      for (const a of ASPECTS) {
        const b = objectBox(kind, a);
        expect(b.y).toBeGreaterThanOrEqual(0);
        expect(b.x).toBeGreaterThanOrEqual(0);
        expect(b.x + b.w).toBeLessThanOrEqual(1 + 1e-9);
        expect(b.y + b.h).toBeLessThanOrEqual(0.85 + 1e-9);
      }
  });
  it("in portrait the lyrics sit above the object (stacked, never overlapping)", () => {
    for (const s of ["B", "D"] as const) {
      expect(STYLES[s].zone.portrait.y).toBeLessThan(objectBox(STYLES[s].layers.object!, "portrait").y);
    }
  });
});

describe("D: crimson wash", () => {
  it("starts strong and settles to crisp white contrast", () => {
    expect(crimsonWash(0)).toBeGreaterThan(0.4);
    expect(crimsonWash(1)).toBeLessThan(crimsonWash(0));
    expect(crimsonWash(2.6)).toBe(0);
    expect(crimsonWash(20)).toBe(0);
  });
});

describe("B: reel and C: grain", () => {
  it("the reel turns slowly and steadily", () => {
    expect(reelAngle(1) - reelAngle(0)).toBeGreaterThan(0);
    expect(reelAngle(1) - reelAngle(0)).toBeLessThan(30); // degrees per second
  });
  it("grain changes every frame but is the same for the same frame (preview == MP4)", () => {
    expect(grainSeed(10)).toBe(grainSeed(10));
    expect(grainSeed(10)).not.toBe(grainSeed(11));
  });
});


describe("styles are data (examples): every layer is a switch any style can use", () => {
  it("each ready style declares its layers; F is pending and declares none", () => {
    for (const st of Object.values(STYLES)) {
      expect(st.layers).toBeDefined();
      if (!st.ready) expect(Object.values(st.layers).filter(Boolean)).toHaveLength(0);
    }
    expect(STYLES.A.layers.reflection).toBe(true);
    expect(STYLES.B.layers.object).toBe("reel");
    expect(STYLES.C.layers.grain && STYLES.C.layers.streaks && STYLES.C.layers.backdrop).toBeTruthy();
    expect(STYLES.D.layers.object).toBe("case");
    expect(STYLES.D.layers.wash).toBe("#B3121F");
  });
});
