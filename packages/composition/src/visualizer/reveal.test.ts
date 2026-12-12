import { describe, expect, it } from "vitest";
import type { CaptionLine } from "../types";
import { blockState, buildBlocks, HOLD_S, revealChars, WIPE_S } from "./reveal";

const row = (id: string, words: [string, number, number][]): CaptionLine =>
  ({ id, y: 0.72, words: words.map(([w, start, end]) => ({ w, start, end })) });

describe("buildBlocks", () => {
  it("stacks a row into short lines of at most 3 words, keeping the exact words", () => {
    const b = buildBlocks([row("l1", [["poți", 1, 1.2], ["să", 1.2, 1.3], ["mă", 1.3, 1.4], ["ștergi", 1.4, 1.9],
                                      ["din", 1.9, 2], ["trecut", 2, 2.6]])]);
    expect(b).toHaveLength(1);
    expect(b[0].lines.map((l) => l.map((w) => w.w))).toEqual([["poți", "să", "mă"], ["ștergi", "din", "trecut"]]);
    expect(b[0].adlib).toBe(false);
  });
  it("splits lines evenly (no lonely last word): 4 words → 2 + 2, 5 → 3 + 2", () => {
    const four = buildBlocks([row("l1", [["te-ai", 1, 1.2], ["săturat", 1.2, 1.6], ["de", 1.6, 1.7], ["scuze,", 1.7, 2]])]);
    expect(four[0].lines.map((l) => l.length)).toEqual([2, 2]);
    const five = buildBlocks([row("l1", [["a", 1, 1.1], ["b", 1.1, 1.2], ["c", 1.2, 1.3], ["d", 1.3, 1.4], ["e", 1.4, 1.5]])]);
    expect(five[0].lines.map((l) => l.length)).toEqual([3, 2]);
  });

  it("marks a parenthetical row as an ad-lib", () => {
    const b = buildBlocks([row("l1", [["(cupidon,", 1, 1.4], ["cupidon)", 1.4, 1.9]])]);
    expect(b[0].adlib).toBe(true);
  });
});

describe("revealChars", () => {
  it("shows nothing before the word is sung", () => {
    expect(revealChars({ w: "trecut", start: 2, end: 2.6 }, 1.9)).toBe(0);
  });
  it("shows a short word whole as soon as it is sung", () => {
    expect(revealChars({ w: "din", start: 2, end: 2.1 }, 2)).toBe(3);
  });
  it("reveals a long word fragment by fragment, then whole", () => {
    const w = { w: "ștergi", start: 1, end: 1.6 };
    const a = revealChars(w, 1.0), b = revealChars(w, 1.35), c = revealChars(w, 1.6);
    expect(a).toBeGreaterThan(0);
    expect(a).toBeLessThan(b);
    expect(c).toBe(6);
  });
  it("never cuts a fragment mid-letter for diacritics (counts characters, ș is one)", () => {
    expect(revealChars({ w: "ș", start: 0, end: 0.1 }, 0)).toBe(1);
  });
});

describe("blockState", () => {
  const blocks = buildBlocks([row("l1", [["unu", 1, 1.3], ["doi", 1.3, 1.6]]), row("l2", [["trei", 5, 5.3]])]);
  it("is hidden before, building while sung, holding after", () => {
    expect(blockState(blocks, 0, 0.5).phase).toBe("hidden");
    expect(blockState(blocks, 0, 1.4).phase).toBe("building");
    expect(blockState(blocks, 0, 1.6 + HOLD_S / 2).phase).toBe("holding");
  });
  it("clears with a sideways wipe and is gone before the next block starts", () => {
    const s = blockState(blocks, 0, 1.6 + HOLD_S + WIPE_S / 2);
    expect(s.phase).toBe("clearing");
    expect(s.wipe).toBeGreaterThan(0);
    expect(s.wipe).toBeLessThan(1);
    expect(blockState(blocks, 0, 4.9).phase).toBe("gone");
  });
  it("clears early when the next block starts soon (blocks never overlap)", () => {
    const tight = buildBlocks([row("l1", [["unu", 1, 1.6]]), row("l2", [["doi", 1.8, 2.2]])]);
    expect(blockState(tight, 0, 1.79).phase).toMatch(/clearing|gone/);
    expect(blockState(tight, 0, 1.8).phase).toBe("gone");
  });
});
