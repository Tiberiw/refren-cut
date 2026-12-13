// Shared contract: mirrors services/api/models.py (Project) field for field.
// Owned by lane A. Change it only together with models.py and the fixture project.

export type Part = "prechorus_chorus" | "chorus" | "hook" | "verse" | "bridge";
export type Style = "calm" | "normal" | "hype";
export type PackId = "punch" | "flash" | "cinematic" | "minimal";
export type LookId = "warm" | "cold" | "punchy" | "film";
export type EffectType = "punch_in" | "flash" | "whip" | "shake" | "build_zoom";
export type Transition = "none" | "flash" | "whip" | "zoom" | "fade"; // fade: a slow crossfade (collage)

export interface CaptionStyle {
  font: string;
  highlight: string;
  text: string;
  outline: string;
  /** Each draft is all CAPS or all lowercase (never mixed), at its own size. */
  text_case?: "upper" | "lower";
  size_scale?: number;
}

/** Music-visualizer mode (tasks/visualizer.md). Style F has no reference yet and is never rendered. */
export type VisualStyle = "A" | "B" | "C" | "D" | "E" | "F";
export type VisualMode = "visualizer" | "collage" | "overlay";
export interface Visual {
  style: VisualStyle;
  mode: VisualMode;
  rain: number; // 0-1, raindrops in front of the composition
  symbol?: string | null; // lyric-derived object image, relative to the job folder (e.g. "symbol.png")
  placement?: "beside" | "behind" | null; // missing: behind for portrait, beside for square/landscape
  artwork?: string | null; // generated CD/cover artwork from the lyrics (the jewel-case style)
  // the generated 16:9 visualizer's tree of choices; null on the 9:16 footage modes (they keep `style`)
  typography?: "serif" | "caps" | null;
  object?: "colour" | "mono" | "cd" | null;
  weather?: "rain" | "dry" | "dust" | null; // rain: the refraction lens; dry: texture only
  crimson?: boolean;
  grain?: boolean;
  accent?: string | null; // impact-word colour picked from the generated image
  accent_style?: "neon" | "plain" | null; // the accented word: neon cursive, or off-white cursive
  neon?: string | null; // the neon colour when accent_style is "neon"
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
  visual?: Visual | null;
  meta: Meta;
}

/** Input props of the "Clip" composition. */
export interface ClipProps {
  project: Project;
  assetBase: string; // e.g. http://localhost:8000/files/<job_id>
  fontBase: string; // e.g. http://localhost:8000/fonts
}
