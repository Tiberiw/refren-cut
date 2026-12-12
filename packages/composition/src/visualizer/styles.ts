// Visualizer style presets (tasks/visualizer.md). Plain data, so a style is tuned here, not in components.
// Fonts come from the caption pool (fonts/fonts.json): all have ă â î ș ț.
import type { VisualStyle } from "../types";

export type Aspect = "portrait" | "square" | "landscape";

export interface Zone {
  x: number; // left edge, fraction of width
  w: number; // width, fraction of width
  y: number; // vertical centre of the lyrics, fraction of height
}

/** Reusable layers. Any style can switch any of them on. */
export interface Layers {
  reflection?: boolean; // rippled mirror of the lyrics in the lower band
  object?: "reel" | "case"; // a drawn object in its own zone (film reel, jewel case); the lyrics move aside
  backdrop?: "symbol-mono"; // full-bleed backdrop: the lyric symbol (or footage) in high-contrast black and white
  grain?: number; // monochrome film grain 0-1
  streaks?: boolean; // directional motion-blur streaks as phrases switch
  wash?: string; // opening colour wash that settles into the style's colours
  symbol?: "free" | "artwork" | "off"; // the lyric symbol: placed beside/behind, used as the object's artwork, or hidden
}

export interface StylePreset {
  id: VisualStyle;
  name: string;
  ready: boolean; // false: shown as "Reference pending", never rendered (Style F)
  background: string;
  font: string; // main lyric font
  impactFont: string; // impact words
  text: string; // colour of words not sung yet
  sung: string; // colour of sung words
  impact: string[]; // impact-word colour (the first one; one colour per draft)
  palettes?: string[][]; // curated palettes: one per draft, one colour per phrase (Style E)
  glow: number; // neon glow strength on impact words, px at 1080 wide
  caps: boolean;
  size: number; // lyric size multiplier over the font's pool size
  rain: number; // default raindrop amount 0-1
  specks: number; // floating dust/specks 0-1
  layers: Layers; // which reusable layers this style switches on (styles are examples; new ones are data)
  zone: Record<Aspect, Zone>; // where the lyrics live, per aspect ratio
}

const CENTRE: Record<Aspect, Zone> = {
  portrait: { x: 0.08, w: 0.84, y: 0.42 }, // keeps clear of the bottom 15% and the right-side buttons
  square: { x: 0.08, w: 0.84, y: 0.4 },
  landscape: { x: 0.08, w: 0.5, y: 0.45 },
};

export const STYLES: Record<VisualStyle, StylePreset> = {
  A: {
    id: "A", name: "Rain-glass neon & ripple reflection", ready: true,
    background: "#000000", font: "Anton", impactFont: "Pacifico",
    text: "#BFC6CC", sung: "#FFFFFF", impact: ["#38B6FF"], glow: 26, caps: true, size: 1.0,
    rain: 0.75, specks: 0, layers: { reflection: true, symbol: "free" },
    zone: { portrait: { x: 0.06, w: 0.88, y: 0.5 }, square: { x: 0.08, w: 0.84, y: 0.42 },
            landscape: { x: 0.08, w: 0.5, y: 0.45 } },
  },
  B: {
    id: "B", name: "Vintage film reel & starfield", ready: true,
    background: "#0A0A0A", font: "DM Serif Display", impactFont: "DM Serif Display",
    text: "#9C9C9C", sung: "#F2F2F2", impact: ["#F2F2F2"], glow: 0, caps: false, size: 0.95,
    rain: 0, specks: 0.7, layers: { object: "reel", symbol: "off" },
    zone: { portrait: { x: 0.08, w: 0.84, y: 0.3 }, square: { x: 0.06, w: 0.52, y: 0.5 },
            landscape: { x: 0.08, w: 0.5, y: 0.45 } }, // 5-62% of the width beside the reel
  },
  C: {
    id: "C", name: "Monochrome subway portrait & motion blur", ready: true,
    background: "#000000", font: "Bebas Neue", impactFont: "Bebas Neue",
    text: "#D8D8D8", sung: "#FFFFFF", impact: ["#FFFFFF"], glow: 0, caps: true, size: 1.15,
    rain: 0, specks: 0,
    layers: { backdrop: "symbol-mono", grain: 0.35, streaks: true, symbol: "off" },
    zone: { portrait: { x: 0.08, w: 0.84, y: 0.6 }, square: { x: 0.08, w: 0.84, y: 0.6 },
            landscape: { x: 0.08, w: 0.5, y: 0.6 } }, // middle/lower-middle band, 45-75% of the height
  },
  D: {
    id: "D", name: "Jewel-case CD & editorial serif", ready: true,
    background: "#000000", font: "DM Serif Display", impactFont: "DM Serif Display",
    text: "#BDBDBD", sung: "#FFFFFF", impact: ["#FFFFFF"], glow: 0, caps: false, size: 0.95,
    rain: 0.1, specks: 0,
    layers: { object: "case", wash: "#B3121F", symbol: "artwork" },
    zone: { portrait: { x: 0.08, w: 0.84, y: 0.3 }, square: { x: 0.08, w: 0.5, y: 0.5 },
            landscape: { x: 0.08, w: 0.5, y: 0.45 } }, // 8-58% of the width beside the case
  },
  E: {
    id: "E", name: "Multi-colour neon kinetic typography", ready: true,
    background: "#070709", font: "Poppins Black", impactFont: "Poppins Black",
    text: "#9A9AA6", sung: "#FFFFFF",
    impact: ["#FF2DCB"], glow: 30, caps: false,
    palettes: [["#FF2DCB", "#2DE2FF", "#B98CFF"], ["#FF8A2D", "#FFE53A", "#FF4FA3"], ["#9BFF3A", "#2DE2FF", "#FFFFFF"],
               ["#FF4FA3", "#FF8A2D", "#FFFFFF"]],
    size: 1.05, rain: 0.25, specks: 0.5, layers: { symbol: "free" }, zone: CENTRE,
  },
  F: {
    id: "F", name: "Style F — reference image not yet provided", ready: false,
    background: "#000000", font: "Poppins ExtraBold", impactFont: "Poppins ExtraBold",
    text: "#FFFFFF", sung: "#FFFFFF", impact: ["#FFFFFF"], glow: 0, caps: false, size: 1, rain: 0,
    specks: 0, layers: {}, zone: CENTRE,
  },
};

export function aspectOf(width: number, height: number): Aspect {
  if (Math.abs(width - height) < 2) return "square";
  return width > height ? "landscape" : "portrait";
}
