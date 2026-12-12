// Geometry and timing for the reusable visual layers. Styles are examples (tasks/visualizer.md): a style is
// data in styles.ts that switches these layers on, so new styles need no new code. Pure functions.
import type { Aspect } from "./styles";
import type { Box } from "./symbol";

export type ObjectKind = "reel" | "case";

/** Where a drawn object sits (film reel, jewel case). Right zone in square/landscape, below the lyrics in
 *  portrait; never in the bottom 15%. */
export function objectBox(kind: ObjectKind, aspect: Aspect): Box {
  if (kind === "reel") {
    if (aspect === "landscape") return { x: 0.63, w: 0.32, y: 0.2, h: 0.6 }; // 62-95%
    if (aspect === "square") return { x: 0.63, w: 0.34, y: 0.33, h: 0.34 };
    return { x: 0.2, w: 0.6, y: 0.46, h: 0.34 };
  }
  // jewel case, 62-96%
  if (aspect === "landscape") return { x: 0.63, w: 0.32, y: 0.2, h: 0.6 };
  if (aspect === "square") return { x: 0.62, w: 0.34, y: 0.33, h: 0.34 };
  return { x: 0.15, w: 0.7, y: 0.46, h: 0.36 };
}

/** Opening colour wash (e.g. crimson in the jewel-case example): strong at the start, gone after 2.5 s. */
export function crimsonWash(t: number): number {
  const d = 2.5;
  return t >= d ? 0 : 0.6 * (1 - t / d) ** 2;
}

/** Film reel rotation in degrees (slow, steady). */
export function reelAngle(t: number): number {
  return 12 * t;
}

/** Film-grain noise seed for a frame: changes every frame, identical in preview and MP4. */
export function grainSeed(frame: number): number {
  return ((frame * 7919) % 997) + 1;
}
