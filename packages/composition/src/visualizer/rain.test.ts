import { describe, expect, it } from "vitest";
import { makeRain, streakY } from "./rain";

describe("rain", () => {
  it("is the same for the same seed (preview and MP4 match)", () => {
    expect(makeRain(7, 0.6)).toEqual(makeRain(7, 0.6));
    expect(makeRain(7, 0.6)).not.toEqual(makeRain(8, 0.6));
  });
  it("stays sparse and turns off at 0", () => {
    const full = makeRain(1, 1);
    expect(full.beads.length).toBeLessThanOrEqual(90);
    expect(full.streaks.length).toBeLessThanOrEqual(24);
    expect(makeRain(1, 0)).toEqual({ beads: [], streaks: [] });
  });
  it("streaks fall and wrap around the frame", () => {
    const s = { x: 0.5, y0: 0.2, len: 0.05, speed: 0.5, a: 0.2 };
    expect(streakY(s, 0.4)).toBeGreaterThan(streakY(s, 0));
    for (const t of [0, 1, 3.7, 10]) {
      const y = streakY(s, t);
      expect(y).toBeGreaterThanOrEqual(-s.len - 1e-9);
      expect(y).toBeLessThanOrEqual(1);
    }
  });
});
