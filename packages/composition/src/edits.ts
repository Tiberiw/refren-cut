// Pure editor actions on a Project. Every function returns a new Project (input untouched) and ends with
// `normalize`, which applies the same clamps as Python's validate_project, using shared/limits.json.
import { LIMITS } from "./limits";
import type { Adjustment, CaptionStyle, EffectType, LookId, Project, ShotPlacement, Transition, Visual } from "./types";
import { STYLES } from "./visualizer/styles";

const EPS = 1e-6;
const clamp = (v: number, [lo, hi]: [number, number]) => Math.min(hi, Math.max(lo, v));
const round = (v: number) => Math.round(v * 1e6) / 1e6;

function copy(p: Project): Project {
  return structuredClone(p);
}

/** Make shots contiguous from 0 to `length` (each ≥ min_cut where possible). */
function layoutShots(p: Project, cuts: number[]): void {
  // cuts[i] = clip time where shot i starts; cuts[0] = 0.
  const n = p.shots.length;
  for (let i = 0; i < n; i++) {
    const start = i === 0 ? 0 : cuts[i];
    const end = i === n - 1 ? p.length : cuts[i + 1];
    p.shots[i].clip_t = round(start);
    p.shots[i].length = round(Math.max(0, end - start));
  }
}

function currentCuts(p: Project): number[] {
  const cuts: number[] = [];
  let t = 0;
  for (let i = 0; i < p.shots.length; i++) {
    cuts.push(t);
    t += p.shots[i].length;
  }
  return cuts;
}

/** Keep every shot ≥ min_cut by pulling cuts back from the end, then forward from the start. */
function enforceMinCut(cuts: number[], length: number): number[] {
  const m = LIMITS.min_cut;
  const out = [...cuts];
  for (let i = out.length - 1; i >= 1; i--) {
    const end = i === out.length - 1 ? length : out[i + 1];
    if (end - out[i] < m) out[i] = end - m;
  }
  for (let i = 1; i < out.length; i++) {
    if (out[i] - out[i - 1] < m) out[i] = out[i - 1] + m;
  }
  return out;
}

/** Beats and the 8th notes between them: cuts land here (same grid as validate_project). */
export function eighthGrid(beats: number[]): number[] {
  const mids = beats.slice(1).map((b, i) => (beats[i] + b) / 2);
  return [...beats, ...mids].sort((a, b) => a - b);
}

function snapCuts(cuts: number[], beats: number[], length: number): number[] {
  if (!beats.length) return cuts;
  const m = LIMITS.min_cut;
  const out = [...cuts];
  for (let i = 1; i < out.length; i++) {
    const lo = out[i - 1] + m;
    const hi = (i === out.length - 1 ? length : out[i + 1]) - m;
    const candidates = beats.filter((b) => b >= lo - EPS && b <= hi + EPS);
    if (!candidates.length) continue;
    out[i] = candidates.reduce((best, b) => (Math.abs(b - out[i]) < Math.abs(best - out[i]) ? b : best));
  }
  return out;
}

function clampShot(s: ShotPlacement): void {
  s.speed = clamp(s.speed, LIMITS.speed);
  s.punch = clamp(s.punch, LIMITS.punch);
  s.crop_x = clamp(s.crop_x, [0, 1]);
  s.crop_y = clamp(s.crop_y, [0, 1]);
  const maxStart = Math.max(0, s.footage_duration - s.length * s.speed);
  s.footage_start = round(clamp(s.footage_start, [0, maxStart]));
}

/** Same clamps as validate_project. With `snap`, cuts also move to the nearest beat (keeping min_cut). */
export function normalize(input: Project, snap = false): Project {
  const p = copy(input);
  if (p.shots.length) {
    let cuts = currentCuts(p);
    if (snap) cuts = snapCuts(cuts, eighthGrid(p.markers.beats), p.length);
    cuts = enforceMinCut(cuts, p.length);
    layoutShots(p, cuts);
    p.shots.forEach(clampShot);
  }
  p.effects = p.effects
    .filter((e) => e.t >= 0 && e.t < p.length)
    .map((e) => ({
      ...e,
      duration: clamp(e.duration, LIMITS.effect_duration[e.type]),
      intensity: clamp(e.intensity, LIMITS.intensity),
    }));
  for (const k of Object.keys(p.adjustment) as (keyof Adjustment)[]) {
    p.adjustment[k] = clamp(p.adjustment[k], LIMITS.adjustment[k]);
  }
  p.audio.fade_in = clamp(p.audio.fade_in, LIMITS.fade_in);
  p.audio.fade_out = clamp(p.audio.fade_out, LIMITS.fade_out);
  for (const line of p.captions) {
    line.y = clamp(line.y, [0, 1]);
    for (const w of line.words) {
      w.start = clamp(w.start, [0, p.length]);
      w.end = clamp(w.end, [w.start, p.length]);
    }
  }
  return p;
}

function updateShot(p: Project, shotId: string, change: (s: ShotPlacement) => void): Project {
  const out = copy(p);
  const s = out.shots.find((x) => x.id === shotId);
  if (s) change(s);
  return normalize(out);
}

/** Move the cut after shot `shotIndex` one beat later (+1) or earlier (−1). The next shot keeps its end frame.
 *  Without snapping, moves by the median beat gap. Returns `p` unchanged if the move would break min_cut. */
export function nudgeCut(p: Project, shotIndex: number, beats: -1 | 1, snap = true): Project {
  const left = p.shots[shotIndex];
  const right = p.shots[shotIndex + 1];
  if (!left || !right) return p;
  const cut = right.clip_t;
  const grid = p.markers.beats;
  let target: number | undefined;
  if (snap && grid.length) {
    target = beats > 0 ? grid.find((b) => b > cut + EPS) : [...grid].reverse().find((b) => b < cut - EPS);
  } else {
    const gaps = grid.slice(1).map((b, i) => b - grid[i]).sort((a, b) => a - b);
    const step = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 0.5;
    target = cut + beats * step;
  }
  if (target === undefined) return p;
  const rightEnd = right.clip_t + right.length;
  if (target - left.clip_t < LIMITS.min_cut - EPS || rightEnd - target < LIMITS.min_cut - EPS) return p;
  const out = copy(p);
  const delta = target - cut;
  out.shots[shotIndex].length = round(target - left.clip_t);
  const r = out.shots[shotIndex + 1];
  r.clip_t = round(target);
  r.length = round(rightEnd - target);
  r.footage_start = round(r.footage_start + delta * r.speed);
  return normalize(out);
}

export function slip(p: Project, shotId: string, deltaSec: number): Project {
  return updateShot(p, shotId, (s) => {
    s.footage_start += deltaSec;
  });
}

export function moveCrop(p: Project, shotId: string, x: number, y: number): Project {
  return updateShot(p, shotId, (s) => {
    s.crop_x = x;
    s.crop_y = y;
  });
}

export function setSpeed(p: Project, shotId: string, speed: number): Project {
  return updateShot(p, shotId, (s) => {
    s.speed = speed;
  });
}

export function setFrameBlend(p: Project, shotId: string, on: boolean): Project {
  return updateShot(p, shotId, (s) => {
    s.frame_blend = on;
  });
}

export function setPunch(p: Project, shotId: string, punch: number): Project {
  return updateShot(p, shotId, (s) => {
    s.punch = punch;
  });
}

export function setTransition(p: Project, shotId: string, t: Transition): Project {
  return updateShot(p, shotId, (s) => {
    s.transition_in = t;
  });
}

export interface SwapSource {
  shot_ref: string;
  footage: string;
  start: number;
  end: number;
  footage_duration?: number;
}

/** Put another analysed shot in this slot. A shot already used elsewhere in the clip is refused (`p` returned). */
export function swapShot(p: Project, shotId: string, shot: SwapSource): Project {
  if (p.shots.some((s) => s.id !== shotId && s.shot_ref === shot.shot_ref)) return p;
  return updateShot(p, shotId, (s) => {
    const sameFile = s.footage === shot.footage;
    s.shot_ref = shot.shot_ref;
    s.footage = shot.footage;
    s.footage_start = shot.start;
    s.footage_duration = shot.footage_duration ?? (sameFile ? s.footage_duration : Math.max(shot.end, shot.start));
  });
}

export function toggleEffectType(p: Project, type: EffectType, on: boolean): Project {
  const out = copy(p);
  out.effects_enabled[type] = on;
  return normalize(out);
}

export function setEffect(p: Project, effectId: string, change: { intensity?: number; duration?: number }): Project {
  const out = copy(p);
  const e = out.effects.find((x) => x.id === effectId);
  if (e) {
    if (change.intensity !== undefined) e.intensity = change.intensity;
    if (change.duration !== undefined) e.duration = change.duration;
  }
  return normalize(out);
}

export function deleteEffect(p: Project, effectId: string): Project {
  const out = copy(p);
  out.effects = out.effects.filter((e) => e.id !== effectId);
  return normalize(out);
}

export function setLook(p: Project, look: LookId, adjustment: Adjustment): Project {
  const out = copy(p);
  out.look = look;
  out.adjustment = { ...adjustment };
  return normalize(out);
}

export function setAdjustment(p: Project, key: keyof Adjustment, value: number): Project {
  const out = copy(p);
  out.adjustment[key] = value;
  return normalize(out);
}

export function setFade(p: Project, which: "in" | "out", seconds: number): Project {
  const out = copy(p);
  if (which === "in") out.audio.fade_in = seconds;
  else out.audio.fade_out = seconds;
  return normalize(out);
}

/** Fix a caption word's text or timing; times stay between the neighbouring words and inside the clip. */
export function fixWord(p: Project, lineId: string, wordIndex: number,
                        change: { w?: string; start?: number; end?: number }): Project {
  const out = copy(p);
  const line = out.captions.find((l) => l.id === lineId);
  const word = line?.words[wordIndex];
  if (!line || !word) return p;
  if (change.w !== undefined) word.w = change.w;
  const lo = wordIndex > 0 ? line.words[wordIndex - 1].end : 0;
  const hi = wordIndex < line.words.length - 1 ? line.words[wordIndex + 1].start : out.length;
  word.start = clamp(change.start ?? word.start, [lo, hi]);
  word.end = clamp(change.end ?? word.end, [lo, hi]);
  if (word.end <= word.start) {
    word.end = Math.min(hi, word.start + 0.05);
    if (word.end <= word.start) word.start = Math.max(lo, word.end - 0.05);
  }
  word.start = round(word.start);
  word.end = round(word.end);
  return normalize(out);
}

export function setCaptionStyle(p: Project, style: CaptionStyle): Project {
  const out = copy(p);
  out.caption_style = { ...style };
  return normalize(out);
}

/** Music visualizer: change the style, symbol placement or rain. A style that isn't ready (F: reference
 *  pending) is refused; a footage project is left alone. */
/** Neon accent colours (keep in step with services/api/project.py NEONS). */
export const NEONS = ["#38B6FF", "#FF2D95", "#B26BFF", "#9BFF3A"];

export function setVisual(p: Project, change: Partial<Pick<Visual, "style" | "placement" | "rain" | "typography" |
  "object" | "weather" | "crimson" | "grain" | "accent_style" | "neon">>): Project {
  if (!p.visual) return p;
  if (change.style && !STYLES[change.style].ready) return p;
  const out = copy(p);
  out.visual = { ...out.visual!, ...change };
  if (change.rain !== undefined) out.visual.rain = Math.max(0, Math.min(1, change.rain));
  if (change.weather) out.visual.rain = change.weather === "rain" && !out.visual.object ? 0.85 : 0;
  if (change.accent_style === "neon" && !out.visual.neon) out.visual.neon = NEONS[Math.abs(out.seed) % NEONS.length];
  return out;
}
