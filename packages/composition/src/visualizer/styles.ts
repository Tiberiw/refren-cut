// Visualizer style presets (tasks/visualizer.md). Plain data, so a style is tuned here, not in components.
// Fonts come from the caption pool (fonts/fonts.json): all have ă â î ș ț.
import type { VisualStyle } from "../types";

export type Aspect = "portrait" | "square" | "landscape";

export interface Zone {
  x: number; // left edge, fraction of width
  w: number; // width, fraction of width
  y: number; // vertical centre of the lyrics, fraction of height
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
  impact: string[]; // impact-word colours (cycled on beats where there are several)
  glow: number; // neon glow strength on impact words, px at 1080 wide
  caps: boolean;
  size: number; // lyric size multiplier over the font's pool size
  rain: number; // default raindrop amount 0-1
  reflection: boolean; // rippled mirror of the lyrics in the lower band (Style A)
  specks: number; // floating dust/specks 0-1
  zone: Record<Aspect, Zone>; // where the lyrics live, per aspect ratio
}

const CENTRE: Record<Aspect, Zone> = {
  portrait: { x: 0.08, w: 0.84, y: 0.42 }, // keeps clear of the bottom 15% and the right-side buttons
  square: { x: 0.08, w: 0.84, y: 0.4 },
  landscape: { x: 0.12, w: 0.76, y: 0.45 },
};

export const STYLES: Record<VisualStyle, StylePreset> = {
  A: {
    id: "A", name: "Rain-glass neon & ripple reflection", ready: true,
    background: "#000000", font: "Anton", impactFont: "Pacifico",
    text: "#BFC6CC", sung: "#FFFFFF", impact: ["#38B6FF"], glow: 26, caps: true, size: 1.0,
    rain: 0.75, reflection: true, specks: 0,
    zone: { portrait: { x: 0.06, w: 0.88, y: 0.5 }, square: { x: 0.08, w: 0.84, y: 0.42 },
            landscape: { x: 0.15, w: 0.7, y: 0.4 } },
  },
  B: {
    id: "B", name: "Vintage film reel & starfield", ready: false,
    background: "#0A0A0A", font: "DM Serif Display", impactFont: "DM Serif Display",
    text: "#BDBDBD", sung: "#F2F2F2", impact: ["#F2F2F2"], glow: 0, caps: false, size: 1.0,
    rain: 0, reflection: false, specks: 0.6, zone: CENTRE,
  },
  C: {
    id: "C", name: "Monochrome subway portrait & motion blur", ready: false,
    background: "#000000", font: "Bebas Neue", impactFont: "Bebas Neue",
    text: "#DDDDDD", sung: "#FFFFFF", impact: ["#FFFFFF"], glow: 0, caps: true, size: 1.1,
    rain: 0, reflection: false, specks: 0, zone: CENTRE,
  },
  D: {
    id: "D", name: "Jewel-case CD & editorial serif", ready: false,
    background: "#000000", font: "DM Serif Display", impactFont: "DM Serif Display",
    text: "#CFCFCF", sung: "#FFFFFF", impact: ["#FFFFFF"], glow: 0, caps: false, size: 1.0,
    rain: 0.15, reflection: false, specks: 0, zone: CENTRE,
  },
  E: {
    id: "E", name: "Multi-colour neon kinetic typography", ready: true,
    background: "#070709", font: "Poppins Black", impactFont: "Poppins Black",
    text: "#9A9AA6", sung: "#FFFFFF",
    impact: ["#FF2DCB", "#2DE2FF", "#FF4FA3", "#9BFF3A", "#FFE53A", "#FF8A2D"], glow: 30, caps: false,
    size: 1.05, rain: 0.25, reflection: false, specks: 0.5, zone: CENTRE,
  },
  F: {
    id: "F", name: "Style F — reference image not yet provided", ready: false,
    background: "#000000", font: "Poppins ExtraBold", impactFont: "Poppins ExtraBold",
    text: "#FFFFFF", sung: "#FFFFFF", impact: ["#FFFFFF"], glow: 0, caps: false, size: 1, rain: 0,
    reflection: false, specks: 0, zone: CENTRE,
  },
};

export function aspectOf(width: number, height: number): Aspect {
  if (Math.abs(width - height) < 2) return "square";
  return width > height ? "landscape" : "portrait";
}
