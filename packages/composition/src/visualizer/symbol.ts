// The lyric-derived symbolic object (tasks/visualizer.md): where it sits and how it moves. Pure functions.
import type { Aspect, Zone } from "./styles";

export type Placement = "beside" | "behind";

export interface Box {
  x: number; // left, fraction of width
  y: number; // top, fraction of height
  w: number; // fraction of width
  h: number; // fraction of height
}

const SAFE_BOTTOM = 0.85; // never into the bottom 15%

/** Where the object sits. Beside: right zone 60-92% of the width, vertically centred. Behind: centred. */
export function symbolBox(placement: Placement, aspect: Aspect): Box {
  const cy = aspect === "portrait" ? 0.42 : 0.5;
  if (placement === "beside") {
    const w = 0.32; // 60%-92%
    const h = aspect === "portrait" ? 0.18 : aspect === "square" ? 0.32 : 0.56; // square object, any frame
    return { x: 0.6, w, y: cy - h / 2, h };
  }
  const w = aspect === "landscape" ? 0.42 : 0.86;
  const h = aspect === "portrait" ? 0.48 : 0.74;
  const y = Math.min(cy - h / 2, SAFE_BOTTOM - h);
  return { x: 0.5 - w / 2, w, y, h };
}

/** The lyric zone with the object in place: beside moves the lyrics left (clear of the object's zone). */
export function lyricZoneFor(placement: Placement, zone: Zone): Zone {
  if (placement === "behind") return zone;
  return { x: 0.06, w: 0.52, y: zone.y };
}

export function defaultPlacement(aspect: Aspect): Placement {
  return aspect === "portrait" ? "behind" : "beside";
}

/** Slow ambient motion: a gentle breath and drift (no beat effects on the object). */
export function symbolMotion(t: number): { scale: number; dy: number; light: number } {
  return {
    scale: 1 + 0.018 * Math.sin((2 * Math.PI * t) / 9),
    dy: 0.006 * Math.sin((2 * Math.PI * t) / 13 + 1),
    light: 0.5 + 0.5 * Math.sin((2 * Math.PI * t) / 11), // slow light drift across the object
  };
}
