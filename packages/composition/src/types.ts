// Shared contract: mirrors services/api/models.py (Project) field for field.
// Owned by lane A. Change it only together with models.py and the fixture project.

export type Part = "prechorus_chorus" | "chorus" | "hook" | "verse" | "bridge";
export type Style = "calm" | "normal" | "hype";
export type PackId = "punch" | "flash" | "cinematic" | "minimal";
export type LookId = "warm" | "cold" | "punchy" | "film";
export type EffectType = "punch_in" | "flash" | "whip" | "shake" | "build_zoom";
export type Transition = "none" | "flash" | "whip" | "zoom";

export interface CaptionStyle {
  font: string;
  highlight: string;
  text: string;
  outline: string;
  /** Mixed sizes: the longest word(s) of a row in `font`, the others in `small_font` at `small_scale`. */
  small_font?: string;
  small_scale?: number;
}

export interface Adjustment {
  exposure: number;
  contrast: number;
  saturation: number;
  temperature: number;
  vignette: number;
  grain: number;
}

export interface ShotPlacement {
  id: string;
  shot_ref: string;
  clip_t: number;
  length: number;
  footage: string;
  footage_start: number;
  footage_duration: number;
  speed: number;
  frame_blend: boolean;
  crop_x: number;
  crop_y: number;
  punch: number;
  transition_in: Transition;
}

export interface Effect {
  id: string;
  t: number;
  type: EffectType;
  duration: number;
  intensity: number;
}

export interface Word {
  w: string;
  start: number;
  end: number;
}

export interface CaptionLine {
  id: string;
  words: Word[];
  y: number;
}

export interface Section {
  start: number;
  end: number;
  label: string;
}

export interface Markers {
  beats: number[];
  downbeats: number[];
  kicks: number[];
  snares: number[];
  vocal_peaks: number[];
  sections: Section[];
}

export interface Meta {
  reason: string;
  tiktok_caption: string;
  score: number | null;
  ai_pick: boolean;
  variant_of: string | null;
  edited_by: "ai" | "human";
}

export interface Project {
  version: number;
  job_id: string;
  clip_id: string;
  song_start: number;
  length: number;
  fps: number; // always 30
  width: number; // always 1080
  height: number; // always 1920
  part: Part;
  style: Style;
  pack: PackId;
  look: LookId;
  seed: number;
  caption_style: CaptionStyle;
  adjustment: Adjustment;
  shots: ShotPlacement[];
  effects: Effect[];
  effects_enabled: Record<EffectType, boolean>;
  captions: CaptionLine[];
  audio: { src: string; fade_in: number; fade_out: number };
  markers: Markers;
  meta: Meta;
}

/** Input props of the "Clip" composition. */
export interface ClipProps {
  project: Project;
  assetBase: string; // e.g. http://localhost:8000/files/<job_id>
  fontBase: string; // e.g. http://localhost:8000/fonts
}
