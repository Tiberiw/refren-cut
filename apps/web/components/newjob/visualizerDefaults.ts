import { STYLES } from "@composition/visualizer/styles";

/** Default picks: the first four ready styles, one per draft (A, B, C, D today). */
export const DEFAULT_VISUAL_STYLES: string[] = Object.values(STYLES).filter((s) => s.ready).slice(0, 4).map((s) => s.id);
