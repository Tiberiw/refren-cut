import { describe, expect, it } from "vitest";
import { captionCase } from "./timing";
import { eighthGrid } from "./edits";

describe("captionCase", () => {
  it("is all CAPS by default and all lowercase when the draft says so", () => {
    expect(captionCase({ font: "Anton", highlight: "#000000", text: "#000000", outline: "#000000" })).toBe("uppercase");
    expect(captionCase({ font: "Anton", highlight: "#000000", text: "#000000", outline: "#000000", text_case: "lower" })).toBe("lowercase");
  });
});

describe("eighthGrid", () => {
  it("adds the 8th notes between beats", () => {
    expect(eighthGrid([0, 0.5, 1])).toEqual([0, 0.25, 0.5, 0.75, 1]);
  });
});
