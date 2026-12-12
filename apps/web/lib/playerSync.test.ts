import { describe, expect, it } from "vitest";
import { seekTarget } from "./playerSync";

describe("seekTarget: when the Player must jump to the playhead", () => {
  it("paused: always follows the playhead (scrub, clicks, nudges)", () => {
    expect(seekTarget({ playerFrame: 10, t: 2, fps: 30, playing: false })).toBe(60);
  });
  it("paused and already there: no seek", () => {
    expect(seekTarget({ playerFrame: 60, t: 2, fps: 30, playing: false })).toBeNull();
  });
  it("playing: the Player drives time, small differences are ignored", () => {
    expect(seekTarget({ playerFrame: 60, t: 2.1, fps: 30, playing: true })).toBeNull();
  });
  it("playing but the playhead jumped (click on the ruler): seek", () => {
    expect(seekTarget({ playerFrame: 60, t: 10, fps: 30, playing: true })).toBe(300);
  });
});
