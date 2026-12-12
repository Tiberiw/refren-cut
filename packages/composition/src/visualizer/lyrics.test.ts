import { describe, expect, it } from "vitest";
import type { CaptionLine } from "../types";
import { beatPulse, impactWords, livePhrases, toPhrases } from "./lyrics";

const w = (text: string, start: number) => ({ w: text, start, end: start + 0.3 });
const line = (id: string, words: [string, number][]): CaptionLine => ({ id, y: 0.72, words: words.map(([t, s]) => w(t, s)) });

describe("impactWords", () => {
  it("picks the meaningful long word, never a stopword", () => {
    expect(impactWords(["te-ai", "săturat", "de", "scuze"])).toEqual([false, true, false, false]);
  });
  it("picks two in a long phrase", () => {
    expect(impactWords(["poți", "să", "mă", "ștergi", "din", "trecut"]).filter(Boolean)).toHaveLength(2);
  });
  it("leaves a phrase of only stopwords plain", () => {
    expect(impactWords(["și", "eu", "de", "la"])).toEqual([false, false, false, false]);
  });
  it("keeps English stopwords plain too", () => {
    const pick = impactWords(["and", "we", "dance", "tonight"]);
    expect(pick[0] || pick[1]).toBe(false);
    expect(pick.filter(Boolean)).toHaveLength(1);
  });
});

describe("toPhrases", () => {
  it("splits caption rows into clusters of 2-4 words, keeping the exact words", () => {
    const rows = [line("l1", [["poți", 1], ["să", 1.3], ["mă", 1.6], ["ștergi", 1.9], ["din", 2.2], ["trecut", 2.5]])];
    const ph = toPhrases(rows);
    expect(ph.map((p) => p.words.length)).toEqual([3, 3]);
    expect(ph.flatMap((p) => p.words.map((x) => x.w))).toEqual(["poți", "să", "mă", "ștergi", "din", "trecut"]);
    expect(ph[0].start).toBe(1);
    expect(ph[1].start).toBe(1.9);
  });
  it("keeps a 1-word row as its own phrase", () => {
    expect(toPhrases([line("l1", [["Șoaptă", 4]])]).map((p) => p.words.length)).toEqual([1]);
  });
});

describe("livePhrases", () => {
  const ph = toPhrases([line("l1", [["unu", 1], ["doi", 1.3]]), line("l2", [["trei", 3], ["patru", 3.3]])]);
  it("shows nothing long before the first phrase", () => {
    expect(livePhrases(ph, 0)).toEqual([]);
  });
  it("brings the next phrase in shortly before it is sung", () => {
    const v = livePhrases(ph, 0.9);
    expect(v).toHaveLength(1);
    expect(v[0].enter).toBeGreaterThan(0);
    expect(v[0].enter).toBeLessThan(1);
  });
  it("moves the previous phrase away while the new one enters (they never sit on top of each other)", () => {
    const v = livePhrases(ph, 2.9); // phrase 2 starts at 3.0: entering since 2.75, phrase 1 leaving since 2.75
    expect(v.map((x) => x.index)).toEqual([0, 1]);
    const old = v.find((x) => x.index === 0)!;
    expect(old.exit).toBeGreaterThan(0);
    expect(old.exit).toBeLessThan(1);
  });
  it("drops a phrase once it has fully left", () => {
    expect(livePhrases(ph, 5).map((x) => x.index)).toEqual([1]);
  });
});

describe("beatPulse", () => {
  it("is strongest right on a beat and gone shortly after", () => {
    const beats = [1, 2, 3];
    expect(beatPulse(beats, [1], 1.0)).toBeCloseTo(1);
    expect(beatPulse(beats, [1], 2.0)).toBeGreaterThan(0.4);
    expect(beatPulse(beats, [1], 2.0)).toBeLessThan(1);
    expect(beatPulse(beats, [1], 2.5)).toBe(0);
  });
});

describe("phraseOpacity", () => {
  it("over footage the old phrase disappears fast (no ghost text); on black it fades softly", async () => {
    const { phraseOpacity } = await import("./lyrics");
    expect(phraseOpacity(1, 0.3, false)).toBeLessThan(0.3); // over footage
    expect(phraseOpacity(1, 0.2, false)).toBeLessThan(0.2); // gone within ~0.1 s: never under the new line
    expect(phraseOpacity(1, 0.3, true)).toBeGreaterThan(0.4); // on black: visible motion
    expect(phraseOpacity(1, 0, false)).toBe(1);
  });
});
