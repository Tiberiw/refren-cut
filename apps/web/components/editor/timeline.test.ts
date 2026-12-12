import { describe, expect, it } from "vitest";
import { timecode } from "@/lib/format";
import { beatsCrossed, clipPeaks } from "./timelineMath";

describe("timecode", () => {
  it("formats mm:ss.ff at 30 fps", () => {
    expect(timecode(4.4, 30)).toBe("00:04.12");
    expect(timecode(30, 30)).toBe("00:30.00");
    expect(timecode(65.5, 30)).toBe("01:05.15");
    expect(timecode(0, 30)).toBe("00:00.00");
  });
});

describe("beatsCrossed", () => {
  const beats = [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5];
  it("counts beats passed when dragging a cut right or left", () => {
    expect(beatsCrossed(2, 2.2, beats)).toBe(0);
    expect(beatsCrossed(2, 2.6, beats)).toBe(1);
    expect(beatsCrossed(2, 3.1, beats)).toBe(2);
    expect(beatsCrossed(2, 1.4, beats)).toBe(-1);
  });
});

describe("clipPeaks", () => {
  it("takes the song peaks inside the clip window", () => {
    const peaks = Array.from({ length: 100 }, (_, i) => i / 100); // song of 100 s, 1 peak per second
    expect(clipPeaks(peaks, 100, 40, 10)).toEqual(peaks.slice(40, 50));
    expect(clipPeaks([], 100, 40, 10)).toEqual([]);
  });
});
