import { describe, expect, it } from "vitest";
import { buildDisplacement, encode, teardropSlope } from "./displacementCanvas";
import { dropPaint, FAR_RADIUS_PX, rainState, splitByDepth } from "./dropletEngine";
import { RAIN } from "./rainPresets";

const P = RAIN.editorial;

describe("dropletEngine (tasks/rain-refraction.md §3.1)", () => {
  it("is a pure function of seed and time (frame determinism)", () => {
    expect(rainState(7, 3.2, P)).toEqual(rainState(7, 3.2, P));
    expect(rainState(7, 3.2, P)).not.toEqual(rainState(8, 3.2, P));
  });
  it("primary drops are elongated teardrops, 1:1.4 to 1:1.7", () => {
    for (const d of rainState(3, 1, P).drops) {
      expect(d.h / d.w).toBeGreaterThanOrEqual(1.4 - 1e-9);
      expect(d.h / d.w).toBeLessThanOrEqual(1.7 + 1e-9);
    }
  });
  it("50-65% fewer primary drops over the lyric zone, with displacement x0.35 there", () => {
    const many = { ...P, primary: 2000 };
    const drops = rainState(5, 0, many).drops;
    const inZone = drops.filter((d) => d.x >= P.lyricZone[0] && d.x <= P.lyricZone[1]);
    const out = drops.filter((d) => d.x < P.lyricZone[0] || d.x > P.lyricZone[1]);
    const zoneW = P.lyricZone[1] - P.lyricZone[0];
    const ratio = (inZone.length / zoneW) / (out.length / (1 - zoneW));
    expect(ratio).toBeGreaterThanOrEqual(0.35);
    expect(ratio).toBeLessThanOrEqual(0.5);
    const z = inZone.find((d) => !d.moving)!, o = out.find((d) => !d.moving)!;
    expect(z.strength / o.strength).toBeCloseTo(0.35, 1);
  });
  it("moving drops slide down in stick-and-slip steps, not at a constant speed", () => {
    const id = rainState(2, 0, P).drops.find((d) => d.moving)!.id;
    const ys = Array.from({ length: 60 }, (_, i) => rainState(2, i / 30, P).drops.find((d) => d.id === id));
    const path = ys.filter(Boolean).map((d) => d!.y);
    expect(path[path.length - 1]).toBeGreaterThan(path[0]);
    const steps = path.slice(1).map((y, i) => y - path[i]);
    expect(Math.max(...steps) - Math.min(...steps)).toBeGreaterThan(0.0005); // speed varies
  });
  it("moving drops leave a fading trail of micro-beads above them", () => {
    const s = rainState(4, 2.5, P);
    const mover = s.drops.find((d) => d.moving)!;
    const trail = s.beads.filter((b) => b.of === mover.id);
    expect(trail.length).toBeGreaterThan(0);
    expect(trail.every((b) => b.y < mover.y && b.strength < mover.strength)).toBe(true);
  });
  it("micro-condensation: many tiny 2-5 px drops at low strength", () => {
    const s = rainState(1, 0, P);
    expect(s.micro.length).toBeGreaterThan(80);
    for (const m of s.micro) { expect(m.w).toBeGreaterThanOrEqual(2); expect(m.w).toBeLessThanOrEqual(5); expect(m.strength).toBeLessThan(0.3); }
  });
});

describe("displacement encoding (§3.2)", () => {
  it("dry glass is neutral 128", () => {
    expect(encode(0, 0, 1)).toEqual([128, 128]);
    expect(teardropSlope(2, 2).inside).toBe(false);
  });
  it("left edge R>128, right edge R<128; top G>128, bottom G<128 (convex lens)", () => {
    const L = teardropSlope(-0.7, 0.2), R = teardropSlope(0.7, 0.2), T = teardropSlope(0, -0.6), B = teardropSlope(0, 0.85);
    expect(encode(L.dx, L.dy, 1)[0]).toBeGreaterThan(128);
    expect(encode(R.dx, R.dy, 1)[0]).toBeLessThan(128);
    expect(encode(T.dx, T.dy, 1)[1]).toBeGreaterThan(128);
    expect(encode(B.dx, B.dy, 1)[1]).toBeLessThan(128);
  });
  it("the top is tapered: a point the full width at the bottom is outside near the top", () => {
    expect(teardropSlope(0.8, 0.4).inside).toBe(true);
    expect(teardropSlope(0.8, -0.8).inside).toBe(false);
  });
  it("builds an RGBA map: neutral grey where dry, displaced inside a drop", () => {
    const w = 64, h = 36;
    const buf = buildDisplacement(w, h, { drops: [{ id: 0, x: 0.5, y: 0.5, w: 400, h: 600, strength: 1, moving: false }],
                                          beads: [], micro: [] }, 1920);
    expect(buf.length).toBe(w * h * 4);
    expect([buf[0], buf[1], buf[2], buf[3]]).toEqual([128, 128, 128, 255]);
    const px = (x: number, y: number) => (y * w + x) * 4;
    const leftInside = px(Math.round(w * 0.5 - 4), Math.round(h * 0.55));
    expect(buf[leftInside]).toBeGreaterThan(128);
  });
});

describe("depth of field (tasks/visual-remediation-2.md)", () => {
  it("small drops and every trail bead are far (blurred); large drops are near (crisp)", () => {
    const st = rainState(3, 4.0, P);
    const { near, far } = splitByDepth(st);
    expect(near.length + far.length).toBe(st.drops.length + st.beads.length);
    expect(near.every((d) => d.w / 2 >= FAR_RADIUS_PX)).toBe(true);
    expect(far.filter((d) => !("of" in d)).every((d) => d.w / 2 < FAR_RADIUS_PX)).toBe(true);
    expect(st.beads.every((b) => far.includes(b))).toBe(true);
    expect(near.length).toBeGreaterThan(0);
  });
});

describe("each drop reads as water at normal viewing size (user, 13 Dec: 'now they are invisible')", () => {
  it("a glint, a bright inner crescent at the bottom and a dark edge; no white outline (that reads as a bubble)", () => {
    for (const strength of [0.12, 0.5, 1]) {
      const p = dropPaint(strength);
      expect(p.glint).toBeGreaterThanOrEqual(0.5); // the catch-light is what the eye finds first
      expect(p.crescent).toBeGreaterThanOrEqual(0.15); // light from above, flipped by the drop's lens
      expect(p.crescent).toBeLessThanOrEqual(0.35);
      expect(p.edge).toBeGreaterThan(0.2); // the dark outline of real water on glass
      expect(p.body).toBeLessThanOrEqual(0.05); // nearly clear: the scene stays visible through the drop
      expect("rim" in p).toBe(false);
    }
    expect(dropPaint(1).glint).toBeGreaterThan(dropPaint(0.12).glint); // bigger drops catch more light
  });
  it("more and bigger primary drops than the first editorial preset (40, 20-54 px)", () => {
    expect(P.primary).toBeGreaterThanOrEqual(45);
    expect(P.size[1]).toBeGreaterThanOrEqual(60);
  });
});
