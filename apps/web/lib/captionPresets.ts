import type { CaptionStyle } from "@composition/types";

/** Colour presets from docs/caption-style.md. */
export const PRESETS: { name: string; highlight: string; text: string; outline: string }[] = [
  { name: "Classic", highlight: "#FFE500", text: "#FFFFFF", outline: "#000000" },
  { name: "Neon", highlight: "#39FF14", text: "#FFFFFF", outline: "#000000" },
  { name: "Hot pink", highlight: "#FF2D95", text: "#FFFFFF", outline: "#000000" },
  { name: "Ice", highlight: "#00E5FF", text: "#FFFFFF", outline: "#001018" },
  { name: "Gold", highlight: "#FFC94A", text: "#FFF6E0", outline: "#2A1A00" },
  { name: "Clean", highlight: "#FFFFFF", text: "#BBBBBB", outline: "#000000" },
];

export const DEFAULT_CAPTION_STYLE: CaptionStyle = {
  font: "Poppins ExtraBold",
  highlight: "#FFE500",
  text: "#FFFFFF",
  outline: "#000000",
};

export function presetOf(style: CaptionStyle): string | null {
  return PRESETS.find((p) => p.highlight === style.highlight && p.text === style.text && p.outline === style.outline)
    ?.name ?? null;
}
