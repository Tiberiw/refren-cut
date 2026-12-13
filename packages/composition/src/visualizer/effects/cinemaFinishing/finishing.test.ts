import { describe, expect, it } from "vitest";
import { FINISHING, finishingFor, grainLayers, halationShadow, hexToRgb, highlightBytes, phraseSweep,
         smoothstep, vignetteStops, vocalEnergy } from "./finishingConfig";

describe("preset matrix (tasks/cinema-finishing.md §4)", () => {
  it("has the six presets with the spec's values", () => {
    expect(FINISHING.editorial.halation).toMatchObject({ coreIntensity: 0.18, wideIntensity: 0.08, tintHex: "#EEF3FF" });
    expect(FINISHING.A).toMatchObject({ grain: { intensity: 0.025 }, vignette: { strength: 0.32 } });
    expect(FINISHING.A.phraseSweep).toMatchObject({ maxBlurPx: 14, chromaSplitPx: 2.0 });
    expect(FINISHING.C.phraseSweep.maxBlurPx).toBe(24);
    expect(FINISHING.D.halation.tintHex).toBe("#FFE8E8");
    expect(FINISHING.E.vignette.strength).toBe(0.22);
    for (const c of Object.values(FINISHING)) {
      expect(c.halation.threshold).toBe(0.78);
      expect(c.phraseSweep.translateXPx).toBe(-48);
      expect(c.grain.intensity).toBeGreaterThanOrEqual(0.02);
      expect(c.grain.intensity).toBeLessThanOrEqual(0.06);
    }
  });
  it("maps the generated tree: rain -> A, cd -> D, otherwise editorial", () => {
    // the visualizer's grain stays in 0.03-0.04 (tasks/visual-remediation-2.md): preset A's 0.025 is lifted to 0.03
    expect(finishingFor({ weather: "rain", object: "colour", accent_style: "neon", neon: "#FF2D95" }).grain.intensity).toBe(0.03);
    expect(finishingFor({ weather: "dry", object: "mono", accent_style: "plain" }).grain.intensity).toBe(0.035);
    expect(finishingFor({ weather: "dry", object: "cd", accent_style: "neon", neon: "#FF2D95" }).vignette.strength).toBe(0.25);
    expect(finishingFor({ weather: "dry", object: "mono", accent_style: "plain" }).vignette.strength).toBe(0.28);
  });
  it("halation tint: the draft's neon on neon drafts; editorial silver on off-white drafts", () => {
    expect(finishingFor({ weather: "rain", object: "colour", accent_style: "neon", neon: "#FF2D95" }).halation.tintHex).toBe("#FF2D95");
    expect(finishingFor({ weather: "rain", object: "colour", accent_style: "plain" }).halation.tintHex).toBe("#EEF3FF");
    expect(finishingFor({ weather: "dry", object: "cd", accent_style: "plain" }).halation.tintHex).toBe("#EEF3FF");
  });
});

describe("phrase sweep (§3.1)", () => {
  const cfg = FINISHING.editorial.phraseSweep;
  it("at rest: no move, no blur, fully visible", () => {
    expect(phraseSweep(0, cfg)).toEqual({ dxPx: 0, blurPx: 0, chromaPx: 0, opacity: 1 });
  });
  it("cubic ease-in: p = t^3; dx = -48p; blur = 18 sin(pi p); alpha = 1 - p^1.5", () => {
    const s = phraseSweep(0.8, cfg), p = 0.8 ** 3;
    expect(s.dxPx).toBeCloseTo(-48 * p);
    expect(s.blurPx).toBeCloseTo(18 * Math.sin(Math.PI * p));
    expect(s.opacity).toBeCloseTo(1 - p ** 1.5);
    expect(s.chromaPx).toBeCloseTo(2.5 * Math.sin(Math.PI * p));
  });
  it("gone at the end, with the blur back to zero", () => {
    const s = phraseSweep(1, cfg);
    expect(s.opacity).toBeCloseTo(0);
    expect(s.blurPx).toBeCloseTo(0);
    expect(s.dxPx).toBeCloseTo(-48);
  });
});

describe("halation, grain, vignette maths", () => {
  it("smoothstep", () => {
    expect(smoothstep(0.72, 0.92, 0.5)).toBe(0);
    expect(smoothstep(0.72, 0.92, 0.95)).toBe(1);
    expect(smoothstep(0.72, 0.92, 0.82)).toBeCloseTo(0.5);
  });
  it("grain as two blend layers: overlay (zero at black and white, peak in the midtones) + a 25% floor", () => {
    const g = grainLayers(FINISHING.editorial.grain);
    expect(g.overlayOpacity).toBeCloseTo(0.035);
    expect(g.floorOpacity).toBeCloseTo(0.25 * 0.035);
    expect(grainLayers({ ...FINISHING.editorial.grain, enabled: false })).toEqual({ overlayOpacity: 0, floorOpacity: 0 });
  });
  it("vignette stops reproduce 1 - smoothstep(0.65, 1.35, dist)·s, dist in frame heights", () => {
    const stops = vignetteStops(0.28, 1080);
    const at = (d: number) => stops.find((st) => Math.abs(st.px - d * 1080) < 1e-6)!;
    expect(at(0.65).alpha).toBeCloseTo(0);
    expect(at(1.35).alpha).toBeCloseTo(0.28);
    expect(at(1.0).alpha).toBeCloseTo(0.28 * smoothstep(0.65, 1.35, 1.0));
    // the active zones stay clear: the lyric column at 8% width (dist ≈ 0.75) darkens less than 3%
    expect(0.28 * smoothstep(0.65, 1.35, Math.hypot((0.08 - 0.5) * 1.7778, 0))).toBeLessThan(0.03);
  });
  it("hexToRgb", () => {
    expect(hexToRgb("#38B6FF")).toEqual([0x38 / 255, 0xb6 / 255, 1]);
  });
});

describe("halation (§3.2)", () => {
  const h = FINISHING.editorial.halation;
  it("on text: a 4 px pale-silver core and a 22 px tinted wide glow, at the spec's intensities", () => {
    const s = halationShadow(h, 0.5, 1);
    expect(s).toContain("0 0 4px rgba(242, 247, 255, 0.180)");
    expect(s).toContain("0 0 22px rgba(238, 243, 255, 0.080)");
  });
  it("breathes ±10% with the vocals, scaled to the frame", () => {
    expect(halationShadow(h, 1, 1)).toContain("0.198)");
    expect(halationShadow(h, 0, 1)).toContain("0.162)");
    expect(halationShadow(h, 0.5, 2)).toContain("0 0 44px");
  });
  it("off: no shadow", () => {
    expect(halationShadow({ ...h, enabled: false }, 0.5, 1)).toBe("none");
  });
  it("object highlights: dark and mid-grey stay clean; bright areas bleed beyond their edge, tinted", () => {
    const w = 40, hh = 20, img = new Uint8ClampedArray(w * hh * 4);
    for (let i = 0; i < img.length; i += 4) { img[i] = img[i + 1] = img[i + 2] = 150; img[i + 3] = 255; } // luma 0.59
    for (let y = 8; y < 12; y++) for (let x = 18; x < 22; x++) { const i = (y * w + x) * 4; img[i] = img[i + 1] = img[i + 2] = 250; }
    const out = highlightBytes(img, w, hh, { ...h, tintHex: "#38B6FF" }, 0.25);
    const at = (x: number, y: number) => (y * w + x) * 4;
    expect(out[at(2, 2)]).toBe(0); // far away: clean
    expect(out[at(20, 10) + 2]).toBeGreaterThan(0); // on the highlight
    expect(out[at(24, 10) + 2]).toBeGreaterThan(0); // bleeds past the edge
    expect(out[at(27, 10) + 2]).toBeGreaterThan(out[at(27, 10)]); // beyond the core, the wide glow is tinted (blue > red)
  });
});

describe("vocal energy (bloom breathing)", () => {
  const caps = [{ id: "l1", y: 0.7, words: [{ w: "a", start: 1, end: 2 }] }];
  it("0 in silence, 1 mid-word, eased in and out (no strobe)", () => {
    expect(vocalEnergy(caps, 0)).toBe(0);
    expect(vocalEnergy(caps, 1.5)).toBeCloseTo(1);
    const e = vocalEnergy(caps, 1.05);
    expect(e).toBeGreaterThan(0);
    expect(e).toBeLessThan(1);
    expect(vocalEnergy(caps, 2.1)).toBeGreaterThan(0);
    expect(vocalEnergy(caps, 3)).toBe(0);
  });
});
