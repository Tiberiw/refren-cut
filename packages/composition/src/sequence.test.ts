import { describe, expect, it } from "vitest";
import { shotSequence } from "./timing";

describe("shotSequence", () => {
  it("places the shot on its frames", () => {
    const s = shotSequence({ clip_t: 1.5, length: 0.8 }, 30);
    expect(s.from).toBe(45);
    expect(s.durationInFrames).toBe(24);
  });

  it("premounts the next shot a second early so the Player's video is loaded when it appears", () => {
    // Premounting only works when the Sequence has a layout (Remotion turns it off for layout="none").
    const s = shotSequence({ clip_t: 1.5, length: 0.8 }, 30);
    expect(s.premountFor).toBe(30);
    expect("layout" in s).toBe(false);
  });

  it("never gives a sequence zero frames", () => {
    expect(shotSequence({ clip_t: 2, length: 0.001 }, 30).durationInFrames).toBe(1);
  });
});
