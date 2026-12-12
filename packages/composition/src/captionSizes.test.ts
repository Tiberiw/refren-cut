import { describe, expect, it } from "vitest";
import { bigWords } from "./timing";
import { eighthGrid } from "./edits";

describe("bigWords", () => {
  it("makes the longest word of a short row big, the rest small", () => {
    expect(bigWords(["te-ai", "săturat", "de", "scuze"])).toEqual([false, true, false, false]);
  });
  it("makes the two longest big in a row of 5-6 words", () => {
    expect(bigWords(["poți", "să", "mă", "ștergi", "din", "trecut"])).toEqual([false, false, false, true, false, true]);
  });
  it("counts letters, not punctuation", () => {
    expect(bigWords(["oh,", "dragă!!!", "eu..."])).toEqual([false, true, false]);
  });
});

describe("eighthGrid", () => {
  it("adds the 8th notes between beats", () => {
    expect(eighthGrid([0, 0.5, 1])).toEqual([0, 0.25, 0.5, 0.75, 1]);
  });
});
