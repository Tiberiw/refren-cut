import { describe, expect, it } from "vitest";
import { lyricsLayer } from "./Clip";
import { FADE_S, fadeOpacity, shotSequence, transitionIn } from "./timing";

describe("fade (crossfade) transition", () => {
  it("fades the new shot in over FADE_S and stays a pure opacity change", () => {
    expect(fadeOpacity("fade", 0)).toBe(0);
    expect(fadeOpacity("fade", FADE_S / 2)).toBeCloseTo(0.5);
    expect(fadeOpacity("fade", FADE_S)).toBe(1);
    expect(fadeOpacity("none", 0)).toBe(1);
    expect(transitionIn("fade", 0.1)).toEqual(transitionIn("none", 0.1)); // no zoom/whip/flash on a fade
  });

  it("keeps the previous shot on screen under the next one while it fades in", () => {
    const plain = shotSequence({ clip_t: 2, length: 3 }, 30);
    const under = shotSequence({ clip_t: 2, length: 3 }, 30, true);
    expect(under.from).toBe(plain.from);
    expect(under.durationInFrames).toBe(plain.durationInFrames + Math.round(FADE_S * 30));
  });
});

describe("lyrics layer", () => {
  it("uses the visualizer lyrics on collage and overlay reels, captions otherwise", () => {
    expect(lyricsLayer(null)).toBe("captions");
    expect(lyricsLayer({ style: "A", mode: "overlay", rain: 0 })).toBe("visualizer");
    expect(lyricsLayer({ style: "B", mode: "collage", rain: 0 })).toBe("visualizer");
  });
});
