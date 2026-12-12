import { describe, expect, it } from "vitest";
import { accentColor, fitSize } from "./fit";
import { STYLES } from "./styles";

describe("accentColor (no shuffling through every colour)", () => {
  it("a single-colour style uses its one colour everywhere", () => {
    const cs = new Set([0, 1, 2, 3, 4].map((i) => accentColor(STYLES.A, 3, i)));
    expect(cs.size).toBe(1);
  });
  it("Style E: one curated palette per draft, one colour per phrase from it", () => {
    const draft1 = [0, 1, 2, 3, 4, 5].map((i) => accentColor(STYLES.E, 1, i));
    const draft2 = [0, 1, 2, 3, 4, 5].map((i) => accentColor(STYLES.E, 2, i));
    expect(new Set(draft1).size).toBeLessThanOrEqual(3); // a small palette, not all seven neons
    expect(draft1).not.toEqual(draft2); // drafts differ
    expect(accentColor(STYLES.E, 1, 0)).toBe(accentColor(STYLES.E, 1, 0)); // stable per phrase
  });
});

describe("fitSize (every word fits on screen)", () => {
  it("keeps the size when the longest word fits", () => {
    expect(fitSize(100, ["de", "scuze"], 900)).toBe(100);
  });
  it("shrinks so the longest word fits the zone width", () => {
    const s = fitSize(200, ["te-ai", "îndrăgostit"], 600);
    expect(s).toBeLessThan(200);
    expect(s * 11 * 0.62).toBeLessThanOrEqual(600 + 1e-6);
  });
});

describe("impact-word pop never touches its neighbours", () => {
  it("the pop's growth on each side fits inside the word gap, even for a long impact word", async () => {
    const { POP, WORD_GAP } = await import("./Visualizer");
    const longImpactEm = 9 * 0.62 * 1.35; // a 9-letter impact word, in units of the base size
    expect((POP / 2) * longImpactEm).toBeLessThanOrEqual(WORD_GAP);
  });
});
