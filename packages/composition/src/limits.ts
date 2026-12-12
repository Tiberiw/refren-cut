// Every numeric limit, shared with Python (services/api/config.py reads the same file).
import raw from "../../../shared/limits.json";
import type { EffectType } from "./types";

type Range = [number, number];

export interface Limits {
  user_length: Range;
  ai_length: Range;
  max_same_part: number;
  clips_per_job: number;
  min_cut: number;
  max_shot_bars: number;
  speed: Range;
  punch: Range;
  effect_duration: Record<EffectType, Range>;
  build_zoom_max_scale: number;
  shake_max_rotation_deg: number;
  intensity: Range;
  adjustment: Record<"exposure" | "contrast" | "saturation" | "temperature" | "vignette" | "grain", Range>;
  fade_in: Range;
  fade_out: Range;
  caption_words_per_line: Range;
  caption_y: number;
}

export const LIMITS = raw as unknown as Limits;
