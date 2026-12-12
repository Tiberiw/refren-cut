import { describe, expect, it } from "vitest";
import { coverScale } from "./timing";

describe("coverScale", () => {
  it("scales up enough that a sideways slide never shows the frame edge", () => {
    expect(coverScale(0)).toBe(1);
    // sliding by 12 % of the width needs the layer 24 % wider (both edges)
    expect(coverScale(0.12)).toBeCloseTo(1.24);
    expect(coverScale(-0.12)).toBeCloseTo(1.24);
  });
});
