// 16:9 lyric column: progressive reveal (tasks/visualizer.md, "Typography, Progressive Reveal, and Motion").
// Blocks of 2-4 short stacked lines build up word by word and fragment by fragment in sync with the vocals,
// stay anchored, hold briefly, then clear with a fast sideways wipe before the next block. Pure functions.
import type { CaptionLine, Word } from "../types";

export const WORDS_PER_LINE = 3;
export const LEAD_S = 0.08; // a block's first fragment shows this long before it is sung
export const HOLD_S = 0.6; // a finished block stays this long so it can be read
export const WIPE_S = 0.25; // fast horizontal clear
export const FRAGMENT = 3; // letters revealed at a time in a long word

export interface Block {
  lines: Word[][];
  adlib: boolean; // a parenthetical row: small, low-contrast, bottom-centre
  start: number;
  end: number;
}

/** Caption rows → blocks of short stacked lines (at most 3 words per line). The words are never changed. */
export function buildBlocks(rows: CaptionLine[]): Block[] {
  return rows.filter((r) => r.words.length).map((r) => {
    // as few lines as fit WORDS_PER_LINE, split evenly (4 words → 2 + 2, never a lonely last word)
    const count = Math.ceil(r.words.length / WORDS_PER_LINE);
    const base = Math.floor(r.words.length / count);
    let extra = r.words.length % count;
    const lines: Word[][] = [];
    for (let i = 0; i < r.words.length;) {
      const n = base + (extra-- > 0 ? 1 : 0);
      lines.push(r.words.slice(i, i + n));
      i += n;
    }
    const first = r.words[0], last = r.words[r.words.length - 1];
    return { lines, adlib: first.w.trim().startsWith("("), start: first.start, end: last.end };
  });
}

/** How many characters of a word are revealed at t: none before it is sung; a short word whole at once; a
 *  long word fragment by fragment across its sung time (an opening fragment that completes in place). */
export function revealChars(w: Word, t: number): number {
  const chars = Array.from(w.w);
  const n = chars.length;
  if (t < w.start) return 0;
  if (n <= FRAGMENT) return n;
  const pieces = Math.ceil(n / FRAGMENT);
  const dur = Math.max(0.12, w.end - w.start);
  const k = Math.min(pieces, 1 + Math.floor(((t - w.start) / dur) * pieces));
  return Math.min(n, k * FRAGMENT);
}

export type Phase = "hidden" | "building" | "holding" | "clearing" | "gone";

/** Where block i is at time t. It clears after its hold, or early enough that it is gone when the next block
 *  starts (blocks never overlap). `wipe` runs 0 → 1 while clearing. */
export function blockState(blocks: Block[], i: number, t: number): { phase: Phase; wipe: number } {
  const b = blocks[i];
  const next = blocks[i + 1];
  const clearAt = Math.min(b.end + HOLD_S, next ? next.start - LEAD_S - WIPE_S : Infinity);
  const clearStart = Math.max(b.start, clearAt);
  if (t < b.start - LEAD_S) return { phase: "hidden", wipe: 0 };
  if (t >= clearStart + WIPE_S || (next && t >= next.start - LEAD_S)) return { phase: "gone", wipe: 1 };
  if (t >= clearStart) return { phase: "clearing", wipe: (t - clearStart) / WIPE_S };
  if (t < b.end) return { phase: "building", wipe: 0 };
  return { phase: "holding", wipe: 0 };
}
