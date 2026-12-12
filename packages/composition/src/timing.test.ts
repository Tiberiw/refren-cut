import { describe, expect, it } from "vitest";
import {
  activeLine,
  activeWordIndex,
  audioVolume,
  effectTransform,
  gradeFilter,
  gradeTint,
  IDENTITY,
  punchScale,
  shotEntry,
  transitionIn,
} from "./timing";
import type { CaptionLine, Effect, EffectType } from "./types";

const ALL_ON: Record<EffectType, boolean> = { punch_in: true, flash: true, whip: true, shake: true, build_zoom: true };
const fx = (type: EffectType, t: number, duration: number, intensity = 1): Effect => ({ id: "e", type, t, duration, intensity });
const range = (a: number, b: number, step: number) => Array.from({ length: Math.round((b - a) / step) + 1 }, (_, i) => a + i * step);

describe("punchScale", () => {
  it("starts at 1 + punch and eases back to 1 over 0.3 s", () => {
    expect(punchScale(0, 0.12)).toBeCloseTo(1.12, 9);
    expect(punchScale(0.3, 0.12)).toBe(1);
    expect(punchScale(1.0, 0.12)).toBe(1);
    expect(punchScale(0.15, 0.12)).toBeGreaterThan(1);
    expect(punchScale(0.15, 0.12)).toBeLessThan(1.12);
  });
});

describe("effectTransform", () => {
  it("shake stays within ±2° during the burst and is 0 after it", () => {
    const shake = [fx("shake", 1.0, 0.2)];
    for (const t of range(1.0, 1.2, 0.005)) expect(Math.abs(effectTransform(shake, t, ALL_ON, 7).rotateDeg)).toBeLessThanOrEqual(2);
    expect(range(1.0, 1.2, 0.01).some((t) => Math.abs(effectTransform(shake, t, ALL_ON, 7).rotateDeg) > 0.3)).toBe(true);
    expect(effectTransform(shake, 1.3, ALL_ON, 7).rotateDeg).toBe(0);
  });

  it("a disabled effect type is identity", () => {
    const off = { ...ALL_ON, shake: false };
    expect(effectTransform([fx("shake", 1.0, 0.2)], 1.05, off, 7)).toEqual(IDENTITY);
  });

  it("build_zoom never exceeds 1.15 and grows over its duration", () => {
    const z = [fx("build_zoom", 2.0, 4.0)];
    const scales = range(2.0, 6.0, 0.1).map((t) => effectTransform(z, t, ALL_ON, 1).scale);
    expect(Math.max(...scales)).toBeLessThanOrEqual(1.15 + 1e-9);
    expect(scales[scales.length - 2]).toBeGreaterThan(scales[1]);
    expect(effectTransform(z, 6.01, ALL_ON, 1).scale).toBe(1);
  });

  it("flash is a short white overlay, punch_in a scale bump, whip a blur + slide", () => {
    expect(effectTransform([fx("flash", 1, 0.1, 0.5)], 1.0, ALL_ON, 1).flashOpacity).toBeCloseTo(0.5);
    expect(effectTransform([fx("flash", 1, 0.1)], 1.11, ALL_ON, 1).flashOpacity).toBe(0);
    const p = effectTransform([fx("punch_in", 1, 0.3)], 1.03, ALL_ON, 1).scale;
    expect(p).toBeGreaterThan(1.05);
    expect(p).toBeLessThanOrEqual(1.15);
    const w = effectTransform([fx("whip", 1, 0.25)], 1.125, ALL_ON, 1);
    expect(w.blurPx).toBeGreaterThan(5);
    expect(w.translateX).not.toBe(0);
  });

  it("is identity with no effects", () => {
    expect(effectTransform([], 3, ALL_ON, 1)).toEqual(IDENTITY);
  });
});

describe("transitionIn", () => {
  it("flash 0.1 s, whip 0.25 s, zoom extra punch; none is identity", () => {
    expect(transitionIn("flash", 0).flashOpacity).toBeGreaterThan(0.5);
    expect(transitionIn("flash", 0.11)).toEqual(IDENTITY);
    expect(transitionIn("whip", 0.05).blurPx).toBeGreaterThan(0);
    expect(transitionIn("whip", 0.26)).toEqual(IDENTITY);
    expect(transitionIn("zoom", 0).scale).toBeCloseTo(1.1);
    expect(transitionIn("none", 0)).toEqual(IDENTITY);
  });
});

const line = (id: string, words: [string, number, number][]): CaptionLine => ({
  id,
  y: 0.72,
  words: words.map(([w, start, end]) => ({ w, start, end })),
});

describe("captions", () => {
  const l1 = line("l1", [["ȚINE-MĂ", 1.0, 1.4], ["APROAPE", 1.5, 2.0]]);
  const l2 = line("l2", [["TONIGHT", 2.4, 2.8], ["WE", 2.9, 3.0], ["DANCE", 3.1, 3.6]]);

  it("activeWordIndex is -1 before the first word, then the last word started", () => {
    expect(activeWordIndex(l1, 0.5)).toBe(-1);
    expect(activeWordIndex(l1, 1.0)).toBe(0);
    expect(activeWordIndex(l1, 1.45)).toBe(0);
    expect(activeWordIndex(l1, 1.6)).toBe(1);
    expect(activeWordIndex(l1, 9)).toBe(1);
  });

  it("activeLine shows a line slightly before it is sung and until the next one", () => {
    const lines = [l1, l2];
    expect(activeLine(lines, 0.2)).toBe(-1);
    expect(activeLine(lines, 0.9)).toBe(0);
    expect(activeLine(lines, 2.2)).toBe(0);
    expect(activeLine(lines, 2.35)).toBe(1);
    expect(activeLine(lines, 4.0)).toBe(1);
    expect(activeLine(lines, 5.0)).toBe(-1);
  });
});

describe("audioVolume", () => {
  it("fades in and out linearly", () => {
    expect(audioVolume(0, 30, 0.4, 0)).toBe(0);
    expect(audioVolume(0.4, 30, 0.4, 0)).toBe(1);
    expect(audioVolume(0.2, 30, 0.4, 0)).toBeCloseTo(0.5);
    expect(audioVolume(29.6, 30, 0, 0.8)).toBeCloseTo(0.5);
    expect(audioVolume(30, 30, 0, 0.8)).toBe(0);
    expect(audioVolume(10, 30, 0, 0)).toBe(1);
  });
});

describe("grade", () => {
  const zero = { exposure: 0, contrast: 0, saturation: 0, temperature: 0, vignette: 0, grain: 0 };
  it("all-zero adjustment is 'none'", () => {
    expect(gradeFilter(zero)).toBe("none");
    expect(gradeTint(zero)).toBeNull();
  });
  it("maps contrast/saturation/exposure to CSS filters", () => {
    const f = gradeFilter({ ...zero, contrast: 0.3, saturation: -0.2, exposure: 0.1 });
    expect(f).toContain("contrast(");
    expect(f).toContain("saturate(0.8");
    expect(f).toContain("brightness(");
  });
  it("temperature becomes a warm or cool tint", () => {
    expect(gradeTint({ ...zero, temperature: 0.3 })!.color).toMatch(/^rgb\(255/);
    expect(gradeTint({ ...zero, temperature: -0.3 })!.color).toMatch(/255\)$/);
  });
});

import { objectPosition } from "./timing";

describe("objectPosition (9:16 crop around the subject)", () => {
  it("centres a landscape source on subject_x", () => {
    // 16:9 source covering 1080x1920: visible width is 0.316 of the source
    expect(objectPosition(0.5, 0.5, 16 / 9)).toBe("50% 50%");
    expect(objectPosition(0.0, 0.5, 16 / 9)).toBe("0% 50%");
    expect(objectPosition(1.0, 0.5, 16 / 9)).toBe("100% 50%");
    const [x] = objectPosition(0.3, 0.5, 16 / 9).split(" ");
    const p = parseFloat(x) / 100;
    const visibleCentre = p * (1 - 0.31640625) + 0.31640625 / 2;
    expect(visibleCentre).toBeCloseTo(0.3, 3);
  });
  it("a source taller than 9:16 only moves vertically", () => {
    expect(objectPosition(0.2, 0.5, 9 / 16)).toBe("50% 50%");
  });
});


describe("shotEntry: one hit per cut", () => {
  it("a cut with no transition gets the shot's punch-in", () => {
    expect(shotEntry("none", 0.12, 0).scale).toBeCloseTo(1.12);
  });
  it("a zoom transition replaces the punch, never stacks (max 1 + zoom)", () => {
    const t = shotEntry("zoom", 0.12, 0);
    expect(t.scale).toBeCloseTo(transitionIn("zoom", 0).scale);
    expect(t.scale).toBeLessThanOrEqual(1.15);
  });
  it("a whip transition has no punch-in scale on top of its blur", () => {
    const t = shotEntry("whip", 0.12, 0);
    expect(t.scale).toBe(1);
    expect(t.blurPx).toBeGreaterThan(0);
  });
  it("a flash transition has no punch-in either", () => {
    expect(shotEntry("flash", 0.12, 0.05).scale).toBe(1);
  });
});
