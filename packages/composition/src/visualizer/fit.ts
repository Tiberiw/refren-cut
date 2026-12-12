// Colour and size rules shared by every lyric layout. Pure functions.
import type { StylePreset } from "./styles";

/** The highlight colour of a phrase. One colour per draft (no shuffling through every colour); a style with
 *  palettes (E) gets one small curated palette per draft and one colour per phrase from it. */
export function accentColor(style: StylePreset, seed: number, phraseIndex: number): string {
  if (style.palettes?.length) {
    const palette = style.palettes[Math.abs(seed) % style.palettes.length];
    return palette[phraseIndex % palette.length];
  }
  return style.impact[0];
}

const CHAR_W = 0.62; // average glyph width as a fraction of the font size (bold display fonts, conservative)

/** The largest size ≤ `size` at which the longest word fits `widthPx` (words never break or overflow). */
export function fitSize(size: number, words: string[], widthPx: number): number {
  const longest = Math.max(1, ...words.map((w) => Array.from(w).length));
  return Math.min(size, widthPx / (longest * CHAR_W));
}
