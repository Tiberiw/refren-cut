// Pure keyframe / effect math for the composition. Every value is a function of time, so the
// Player preview and the MP4 render draw the same frame.
import { LIMITS } from "./limits";
import type { Adjustment, CaptionLine, CaptionStyle, Effect, EffectType, Transition } from "./types";

export interface Transform {
  scale: number; // multiplies the shot's own scale
  rotateDeg: number;
  translateX: number; // fraction of the frame width
  blurPx: number; // at 1080 px wide
  flashOpacity: number; // white overlay 0–1
}

export const IDENTITY: Transform = Object.freeze({ scale: 1, rotateDeg: 0, translateX: 0, blurPx: 0, flashOpacity: 0 });

const PUNCH_EASE = 0.3; // seconds for a punch-in to ease back to 1
const PUNCH_IN_MAX = 0.1; // effect punch_in at intensity 1 → 110 %
const PUNCH_ATTACK = 0.04;
const WHIP_SHIFT = 0.12;
const WHIP_BLUR = 28;
const SHAKE_HZ = 22;
const TRANSITION = { flash: 0.1, whip: 0.25, zoom: 0.3 } as const;
const ZOOM_EXTRA = 0.1;
const CAPTION_LEAD = 0.15; // show a line this long before its first word
const CAPTION_HOLD = 0.8; // keep the last line this long after its last word

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const easeOutCubic = (p: number) => 1 - Math.pow(1 - p, 3);
const easeInOut = (p: number) => (p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2);

/** Per-cut punch-in: 1 + punch at the cut, easing out to 1 over 0.3 s. */
export function punchScale(tInShot: number, punch: number): number {
  if (punch <= 0 || tInShot >= PUNCH_EASE || tInShot < 0) return 1;
  return 1 + punch * (1 - easeOutCubic(tInShot / PUNCH_EASE));
}

/** Deterministic phase from the clip seed and the effect start, so renders are repeatable. */
function phase(seed: number, t0: number): number {
  const x = Math.sin(seed * 12.9898 + t0 * 78.233) * 43758.5453;
  return (x - Math.floor(x)) * Math.PI * 2;
}

function one(e: Effect, t: number, seed: number): Transform | null {
  const dt = t - e.t;
  if (dt < 0 || dt > e.duration) return null;
  const p = e.duration > 0 ? dt / e.duration : 1;
  const i = clamp(e.intensity, 0, 1);
  switch (e.type) {
    case "punch_in": {
      const env = dt < PUNCH_ATTACK ? dt / PUNCH_ATTACK : 1 - easeOutCubic((dt - PUNCH_ATTACK) / Math.max(1e-6, e.duration - PUNCH_ATTACK));
      return { ...IDENTITY, scale: 1 + Math.min(LIMITS.punch[1], PUNCH_IN_MAX * i) * env };
    }
    case "flash":
      return { ...IDENTITY, flashOpacity: i * (1 - p) };
    case "whip": {
      const s = Math.sin(Math.PI * p);
      return { ...IDENTITY, translateX: -WHIP_SHIFT * i * s, blurPx: WHIP_BLUR * i * s };
    }
    case "shake": {
      const amp = LIMITS.shake_max_rotation_deg * i * (1 - p);
      return { ...IDENTITY, rotateDeg: amp * Math.sin(2 * Math.PI * SHAKE_HZ * dt + phase(seed, e.t)) };
    }
    case "build_zoom": {
      if (dt >= e.duration) return null;
      return { ...IDENTITY, scale: 1 + (LIMITS.build_zoom_max_scale - 1) * i * easeInOut(p) };
    }
  }
}

function combine(a: Transform, b: Transform): Transform {
  return {
    scale: a.scale * b.scale,
    rotateDeg: a.rotateDeg + b.rotateDeg,
    translateX: a.translateX + b.translateX,
    blurPx: Math.max(a.blurPx, b.blurPx),
    flashOpacity: Math.max(a.flashOpacity, b.flashOpacity),
  };
}

/** Sum of all active effects at clip time t. Disabled types are skipped. */
export function effectTransform(effects: Effect[], t: number, enabled: Record<EffectType, boolean>, seed: number): Transform {
  let out: Transform = IDENTITY;
  for (const e of effects) {
    if (enabled[e.type] === false) continue;
    const x = one(e, t, seed);
    if (x) out = combine(out, x);
  }
  if (out.rotateDeg !== 0) {
    const m = LIMITS.shake_max_rotation_deg;
    out = { ...out, rotateDeg: clamp(out.rotateDeg, -m, m) };
  }
  return out;
}

/** The cut's own transition, at time tInShot after the cut. */
export function transitionIn(type: Transition, tInShot: number): Transform {
  if (type === "none" || type === "fade" || tInShot < 0) return IDENTITY; // a fade is opacity only
  const d = TRANSITION[type];
  if (tInShot >= d) return IDENTITY;
  const p = tInShot / d;
  if (type === "flash") return { ...IDENTITY, flashOpacity: 0.85 * (1 - p) };
  if (type === "whip") return { ...IDENTITY, translateX: WHIP_SHIFT * (1 - easeOutCubic(p)), blurPx: WHIP_BLUR * (1 - p) };
  return { ...IDENTITY, scale: 1 + ZOOM_EXTRA * (1 - easeOutCubic(p)) };
}

/** How a shot enters: its transition if it has one, else its punch-in. One hit per cut, never both
 *  (editing rules: never stack punch-in + zoom/whip on the same beat). */
export function shotEntry(transition: Transition, punch: number, tInShot: number): Transform {
  if (transition !== "none") return transitionIn(transition, tInShot);
  return { ...IDENTITY, scale: punchScale(tInShot, punch) };
}

export function compose(...ts: Transform[]): Transform {
  return ts.reduce(combine, IDENTITY);
}

/** Index of the word being sung (the last one that started), −1 before the first word. */
export function activeWordIndex(line: CaptionLine, t: number): number {
  let idx = -1;
  line.words.forEach((w, i) => {
    if (w.start <= t) idx = i;
  });
  return idx;
}

/** Index of the caption line on screen at t, or −1. */
export function activeLine(lines: CaptionLine[], t: number): number {
  for (let i = lines.length - 1; i >= 0; i--) {
    const l = lines[i];
    if (!l.words.length) continue;
    const from = l.words[0].start - CAPTION_LEAD;
    if (t < from) continue;
    const next = lines[i + 1]?.words[0];
    const until = l.words[l.words.length - 1].end + CAPTION_HOLD;
    const end = next ? Math.min(until, next.start - CAPTION_LEAD) : until;
    return t < Math.max(end, l.words[l.words.length - 1].end) ? i : -1;
  }
  return -1;
}

/** Song volume: linear fade-in from 0 and fade-out to 0 at the clip end. */
export function audioVolume(t: number, length: number, fadeIn: number, fadeOut: number): number {
  let v = 1;
  if (fadeIn > 0) v = Math.min(v, clamp(t / fadeIn, 0, 1));
  if (fadeOut > 0) v = Math.min(v, clamp((length - t) / fadeOut, 0, 1));
  return v;
}

const r = (x: number) => Math.round(x * 1000) / 1000;

/** CSS filter for the video layer (captions are never graded). Temperature is a separate tint. */
export function gradeFilter(adj: Adjustment): string {
  const parts: string[] = [];
  if (adj.exposure) parts.push(`brightness(${r(1 + 0.5 * adj.exposure)})`);
  if (adj.contrast) parts.push(`contrast(${r(1 + 0.6 * adj.contrast)})`);
  if (adj.saturation) parts.push(`saturate(${r(1 + adj.saturation)})`);
  return parts.length ? parts.join(" ") : "none";
}

/** Warm (orange) or cool (blue) soft-light tint for temperature, or null. */
export function gradeTint(adj: Adjustment): { color: string; opacity: number } | null {
  if (!adj.temperature) return null;
  const opacity = r(Math.min(1, Math.abs(adj.temperature)) * 0.35);
  return adj.temperature > 0 ? { color: "rgb(255, 150, 60)", opacity } : { color: "rgb(60, 140, 255)", opacity };
}

const FRAME_ASPECT = 9 / 16;
const pct = (p: number) => `${+(clamp(p, 0, 1) * 100).toFixed(2)}%`;

/** CSS object-position that centres the 9:16 cover crop on (cropX, cropY), given the source aspect (w/h). */
export function objectPosition(cropX: number, cropY: number, srcAspect: number = 16 / 9): string {
  if (srcAspect > FRAME_ASPECT) {
    const v = FRAME_ASPECT / srcAspect; // visible fraction of the source width
    return `${pct((cropX - v / 2) / (1 - v))} 50%`;
  }
  if (srcAspect < FRAME_ASPECT) {
    const v = srcAspect / FRAME_ASPECT; // visible fraction of the source height
    return `50% ${pct((cropY - v / 2) / (1 - v))}`;
  }
  return "50% 50%";
}

/** Extra scale so a layer slid sideways by `translateX` (fraction of width) still covers the frame. */
export function coverScale(translateX: number): number {
  return 1 + 2 * Math.abs(translateX);
}

/** Seconds a shot's Sequence mounts before it starts, so the Player has its video loaded and seeked. */
export const PREMOUNT_S = 1;

/** <Sequence> props for one shot. No layout="none": Remotion premounts only Sequences with a layout,
 *  and without premounting short shots show black in the Player while their video loads.
 *  Renders are unaffected (Remotion never premounts while rendering). */
export function shotSequence(shot: { clip_t: number; length: number }, fps: number, underNextFade = false) {
  const from = Math.round(shot.clip_t * fps);
  const to = Math.round((shot.clip_t + shot.length) * fps);
  const extra = underNextFade ? Math.round(FADE_S * fps) : 0; // stays under the next shot while it fades in
  return { from, durationInFrames: Math.max(1, to - from) + extra, premountFor: Math.round(PREMOUNT_S * fps) };
}

/** Crossfade length: the slow collage blends one clip into the next. */
export const FADE_S = 0.6;

/** Opacity of a shot that enters with `type`: a fade goes 0 → 1 over FADE_S, anything else is opaque. */
export function fadeOpacity(type: Transition, tInShot: number): number {
  if (type !== "fade") return 1;
  return Math.max(0, Math.min(1, tInShot / FADE_S));
}

/** A draft's captions are all CAPS or all lowercase, never mixed. */
export function captionCase(style: CaptionStyle): "uppercase" | "lowercase" {
  return style.text_case === "lower" ? "lowercase" : "uppercase";
}
