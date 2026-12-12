import { describe, expect, it } from "vitest";
import fixture from "../../../services/api/tests/fixtures/project.json";
import {
  setVisual,
  deleteEffect, fixWord, moveCrop, normalize, nudgeCut, setAdjustment, setCaptionStyle, setEffect, setFade,
  setFrameBlend, setLook, setPunch, setSpeed, setTransition, slip, swapShot, toggleEffectType,
} from "./edits";
import type { Project } from "./types";

const base = () => structuredClone(fixture) as unknown as Project;

/** Two 2 s shots on a 0.5 s beat grid; cut at 2.0. */
describe("nudgeCut", () => {
  it("+1 moves the cut exactly one beat and the next shot starts there", () => {
    const p = nudgeCut(base(), 0, 1);
    expect(p.shots[0].length).toBeCloseTo(2.5);
    expect(p.shots[1].clip_t).toBeCloseTo(2.5);
    expect(p.shots[1].length).toBeCloseTo(1.5);
    expect(p.shots[0].clip_t + p.shots[0].length).toBeCloseTo(p.shots[1].clip_t);
  });

  it("-1 moves it one beat earlier", () => {
    const p = nudgeCut(base(), 0, -1);
    expect(p.shots[1].clip_t).toBeCloseTo(1.5);
    expect(p.shots[1].length).toBeCloseTo(2.5);
  });

  it("the next shot keeps its end frame: its footage_start moves with the cut", () => {
    const p = nudgeCut(base(), 0, 1);
    expect(p.shots[1].footage_start).toBeCloseTo(6.5);
  });

  it("never makes a shot shorter than min_cut", () => {
    let p = base();
    for (let i = 0; i < 10; i++) p = nudgeCut(p, 0, 1);
    expect(p.shots[1].length).toBeGreaterThanOrEqual(0.35);
    expect(p.shots[1].clip_t).toBeCloseTo(3.5); // last beat leaving ≥ 0.35 s
  });

  it("ignores a shot index without a following cut", () => {
    const p0 = base();
    expect(nudgeCut(p0, 1, 1)).toEqual(p0);
  });
});

describe("slip and speed", () => {
  it("slip moves footage_start but never past the footage end or before 0", () => {
    expect(slip(base(), "s1", 2).shots[0].footage_start).toBeCloseTo(3);
    expect(slip(base(), "s1", 100).shots[0].footage_start).toBeCloseTo(8); // 10 - 2*1.0
    expect(slip(base(), "s1", -100).shots[0].footage_start).toBe(0);
  });

  it("setSpeed clamps to 0.5–2 and keeps the source window inside the footage", () => {
    expect(setSpeed(base(), "s1", 5).shots[0].speed).toBe(2);
    expect(setSpeed(base(), "s1", 0.1).shots[0].speed).toBe(0.5);
    const p = setSpeed(base(), "s2", 2); // starts at 6, needs 4 s of source → must start ≤ 6
    expect(p.shots[1].footage_start + p.shots[1].length * p.shots[1].speed).toBeLessThanOrEqual(10 + 1e-9);
  });

  it("setFrameBlend toggles", () => {
    expect(setFrameBlend(base(), "s1", true).shots[0].frame_blend).toBe(true);
  });
});

describe("shot look", () => {
  it("setPunch clamps to 0.15", () => {
    expect(setPunch(base(), "s1", 0.5).shots[0].punch).toBe(0.15);
  });

  it("moveCrop clamps to 0–1", () => {
    const p = moveCrop(base(), "s1", 1.4, -0.2);
    expect(p.shots[0].crop_x).toBe(1);
    expect(p.shots[0].crop_y).toBe(0);
  });

  it("setTransition sets the transition into a shot", () => {
    expect(setTransition(base(), "s2", "whip").shots[1].transition_in).toBe("whip");
  });
});

describe("swapShot", () => {
  it("puts another shot in place, starting at its start", () => {
    const p = swapShot(base(), "s1", { shot_ref: "clip-7", footage: "proxies/other.mp4", start: 3, end: 6,
                                       footage_duration: 20 });
    expect(p.shots[0]).toMatchObject({ shot_ref: "clip-7", footage: "proxies/other.mp4", footage_start: 3,
                                       footage_duration: 20, clip_t: 0, length: 2 });
  });

  it("rejects a shot already used in the clip", () => {
    const p0 = base();
    expect(swapShot(p0, "s1", { shot_ref: "clip-3", footage: "proxies/clip.mp4", start: 6, end: 8 })).toBe(p0);
  });
});

describe("effects", () => {
  it("toggleEffectType switches a type off", () => {
    expect(toggleEffectType(base(), "flash", false).effects_enabled.flash).toBe(false);
  });

  it("setEffect clamps intensity and duration to the type's limits", () => {
    const p = setEffect(base(), "e2", { intensity: 3, duration: 2 });
    expect(p.effects[1].intensity).toBe(1);
    expect(p.effects[1].duration).toBe(0.4);
  });

  it("deleteEffect removes it", () => {
    expect(deleteEffect(base(), "e1").effects.map((e) => e.id)).toEqual(["e2"]);
  });
});

describe("look, adjustment, fades, captions", () => {
  it("setLook replaces look and adjustment; setAdjustment clamps", () => {
    const adj = { exposure: 0, contrast: 0.3, saturation: -0.1, temperature: -0.2, vignette: 0.3, grain: 0 };
    const p = setLook(base(), "cold", adj);
    expect(p.look).toBe("cold");
    expect(p.adjustment).toEqual(adj);
    expect(setAdjustment(base(), "vignette", 4).adjustment.vignette).toBe(1);
    expect(setAdjustment(base(), "exposure", -3).adjustment.exposure).toBe(-1);
  });

  it("setFade clamps to the fade limits", () => {
    expect(setFade(base(), "in", 3).audio.fade_in).toBe(1);
    expect(setFade(base(), "out", 3).audio.fade_out).toBe(1.5);
    expect(setFade(base(), "out", 0).audio.fade_out).toBe(0);
  });

  it("fixWord changes text and keeps words ordered and inside the line", () => {
    let p = fixWord(base(), "l1", 0, { w: "ȚINE-MĂ!" });
    expect(p.captions[0].words[0].w).toBe("ȚINE-MĂ!");
    p = fixWord(base(), "l1", 0, { end: 1.2 }); // would overlap the next word (starts 0.8)
    expect(p.captions[0].words[0].end).toBeLessThanOrEqual(p.captions[0].words[1].start);
    p = fixWord(base(), "l1", 1, { start: 0.1 }); // would start before the previous word ends (0.7)
    expect(p.captions[0].words[1].start).toBeGreaterThanOrEqual(p.captions[0].words[0].end);
    p = fixWord(base(), "l1", 1, { end: 9 }); // past the clip end
    expect(p.captions[0].words[1].end).toBeLessThanOrEqual(p.length);
    const w = fixWord(base(), "l1", 0, { start: 0.6, end: 0.3 }).captions[0].words[0];
    expect(w.end).toBeGreaterThan(w.start);
  });

  it("setCaptionStyle replaces the style", () => {
    const style = { font: "Anton", highlight: "#39FF14", text: "#FFFFFF", outline: "#000000" };
    expect(setCaptionStyle(base(), style).caption_style).toEqual(style);
  });
});

describe("normalize", () => {
  it("makes shots contiguous from 0 to length and clamps numbers", () => {
    const p = base();
    p.shots[0].clip_t = 0.3;
    p.shots[1].clip_t = 2.7;
    p.shots[1].length = 5;
    p.shots[0].speed = 9;
    p.shots[1].punch = -1;
    p.effects.push({ id: "e3", t: 7, type: "flash", duration: 0.1, intensity: 0.5 });
    p.audio.fade_in = -1;
    const n = normalize(p);
    expect(n.shots[0].clip_t).toBe(0);
    expect(n.shots[1].clip_t).toBeCloseTo(n.shots[0].length);
    expect(n.shots[1].clip_t + n.shots[1].length).toBeCloseTo(n.length);
    expect(n.shots[0].speed).toBe(2);
    expect(n.shots[1].punch).toBe(0);
    expect(n.effects.map((e) => e.id)).toEqual(["e1", "e2"]);
    expect(n.audio.fade_in).toBe(0);
  });

  it("snaps cuts to the 8th-note grid when asked (same grid as validate_project)", () => {
    const p = base();
    p.shots[0].length = 2.2;
    p.shots[1].clip_t = 2.2;
    p.shots[1].length = 1.8;
    expect(normalize(p, true).shots[1].clip_t).toBeCloseTo(2.25); // beats every 0.5 s: 8ths every 0.25 s
    p.shots[0].length = 2.1;
    p.shots[1].clip_t = 2.1;
    p.shots[1].length = 1.9;
    expect(normalize(p, true).shots[1].clip_t).toBeCloseTo(2.0);
  });

  it("leaves a valid project unchanged", () => {
    expect(normalize(base())).toEqual(base());
  });
});

describe("purity", () => {
  it("every edit returns a new object and leaves its input unchanged", () => {
    const edits: ((p: Project) => Project)[] = [
      (p) => nudgeCut(p, 0, 1), (p) => slip(p, "s1", 1), (p) => moveCrop(p, "s1", 0.1, 0.2),
      (p) => setSpeed(p, "s1", 1.5), (p) => setFrameBlend(p, "s1", true), (p) => setPunch(p, "s1", 0.05),
      (p) => swapShot(p, "s1", { shot_ref: "x", footage: "proxies/x.mp4", start: 0, end: 3 }),
      (p) => setTransition(p, "s1", "zoom"), (p) => toggleEffectType(p, "whip", false),
      (p) => setEffect(p, "e1", { intensity: 0.2 }), (p) => deleteEffect(p, "e1"),
      (p) => setLook(p, "warm", p.adjustment), (p) => setAdjustment(p, "grain", 0.5), (p) => setFade(p, "in", 0.5),
      (p) => fixWord(p, "l1", 0, { w: "x" }), (p) => setCaptionStyle(p, { ...p.caption_style, text: "#000000" }),
    ];
    for (const edit of edits) {
      const input = base();
      const out = edit(input);
      expect(input).toEqual(base());
      expect(out).not.toBe(input);
    }
  });
});

describe("setVisual (music visualizer)", () => {
  const vis = () => {
    const p = base();
    p.visual = { style: "A", mode: "visualizer", rain: 0.75, symbol: "symbol.png", placement: null };
    return p;
  };
  it("changes the style, placement and rain", () => {
    const p = setVisual(setVisual(setVisual(vis(), { style: "D" }), { placement: "beside" }), { rain: 0.3 });
    expect(p.visual).toMatchObject({ style: "D", placement: "beside", rain: 0.3 });
  });
  it("keeps the rain between 0 and 1", () => {
    expect(setVisual(vis(), { rain: 4 }).visual!.rain).toBe(1);
    expect(setVisual(vis(), { rain: -1 }).visual!.rain).toBe(0);
  });
  it("refuses a style that is not ready (F: reference pending)", () => {
    expect(setVisual(vis(), { style: "F" }).visual!.style).toBe("A");
  });
  it("leaves a footage project alone", () => {
    const p = base();
    expect(setVisual(p, { style: "B" })).toEqual(p);
  });
});

describe("setVisual on a generated 16:9 visualizer (tree of choices)", () => {
  const gen = () => {
    const p = base();
    p.width = 1920; p.height = 1080; p.shots = [];
    p.visual = { style: "A", mode: "visualizer", rain: 0.85, symbol: "symbol.png", typography: "serif", object: "colour",
                 weather: "rain", crimson: false, grain: false, accent: "#C9A070" };
    return p;
  };
  it("changes typography, object, weather and the extras", () => {
    let p = setVisual(gen(), { typography: "caps" });
    p = setVisual(p, { object: "cd" });
    p = setVisual(p, { weather: "dust" });
    p = setVisual(p, { crimson: true, grain: true });
    expect(p.visual).toMatchObject({ typography: "caps", object: "cd", weather: "dust", crimson: true, grain: true });
  });
  it("rain follows the weather", () => {
    expect(setVisual(gen(), { weather: "dust" }).visual!.rain).toBe(0);
    expect(setVisual(setVisual(gen(), { weather: "dust" }), { weather: "rain" }).visual!.rain).toBeGreaterThan(0.5);
  });
});
