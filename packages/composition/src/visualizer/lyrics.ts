// Visualizer lyric engine: pure functions, so layout, impact and beat timing can be tuned independently.
// Phrases of 2-4 words enter shortly before they are sung and the previous phrase moves away gradually:
// lyrics behave like a live performance, not a static row with one highlighted word.
import type { CaptionLine, Word } from "../types";

export interface Phrase {
  words: Word[];
  start: number; // clip time of the first word
  end: number; // clip time the last word ends
}

export interface LivePhrase {
  index: number;
  phrase: Phrase;
  enter: number; // 0 → 1 while it comes in
  exit: number; // 0 → 1 while it leaves (after the next phrase starts)
}

export const ENTER_S = 0.25; // a phrase starts entering this long before its first word
export const EXIT_S = 0.35; // and leaves over this long, starting when the next phrase starts entering
export const HOLD_S = 1.2; // the last phrase of a run stays this long after it is sung
export const PULSE_S = 0.15; // beat pop length

// Words that never carry the weight of a line (Romanian and English).
const STOP = new Set(
  (
    "și si sa să mă ma te-ai te-am te ne vă va le îi ii o un una unei unui de la în in pe cu din din-ul " +
    "că ca ce cine cum când cand dar sau nu da mai tot toți toate eu tu el ea noi voi ei ele mi-am mi ți ti " +
    "îmi imi îți iti meu mea mei mele tău tau ta tăi său sau lui ei lor am ai are avem aveți au e este sunt " +
    "a al ale cel cea cei cele asta ăsta aia ăla ala aici acolo iar doar prea foarte " +
    "the a an and or but to of in on at for with my your our their his her its i you he she we they me us " +
    "them is are was were be been am it this that so just oh yeah ooh"
  ).split(/\s+/),
);

function letters(w: string): string {
  return w.toLowerCase().replace(/[^\p{L}-]/gu, "");
}

/** Which words of a phrase are its impact words: the longest non-stopword (two in a row of 5+ words).
 *  A phrase of only stopwords has none. The sung text itself is never changed. */
export function impactWords(words: string[]): boolean[] {
  const scored = words
    .map((w, i) => ({ i, l: letters(w), n: letters(w).replace(/-/g, "").length }))
    .filter((x) => x.n >= 3 && !STOP.has(x.l));
  const k = words.length >= 5 ? 2 : 1;
  const pick = new Set(scored.sort((a, b) => b.n - a.n || a.i - b.i).slice(0, k).map((x) => x.i));
  return words.map((_, i) => pick.has(i));
}

/** Caption rows → phrases of 2-4 words (a row of 5-6 splits evenly, 1-word rows stay alone). */
export function toPhrases(lines: CaptionLine[]): Phrase[] {
  const out: Phrase[] = [];
  for (const line of lines) {
    const ws = line.words;
    if (!ws.length) continue;
    const parts = Math.ceil(ws.length / 4);
    const base = Math.floor(ws.length / parts);
    let extra = ws.length % parts;
    let i = 0;
    for (let p = 0; p < parts; p++) {
      const n = base + (extra-- > 0 ? 1 : 0);
      const chunk = ws.slice(i, i + n);
      i += n;
      out.push({ words: chunk, start: chunk[0].start, end: chunk[chunk.length - 1].end });
    }
  }
  return out;
}

const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const ease = (x: number) => 1 - (1 - clamp01(x)) ** 3;

/** The phrases on screen at time t: the current one (entering or in) and the previous one moving away. */
export function livePhrases(phrases: Phrase[], t: number): LivePhrase[] {
  const out: LivePhrase[] = [];
  phrases.forEach((phrase, index) => {
    const next = phrases[index + 1];
    const leaveAt = next ? next.start - ENTER_S : phrase.end + HOLD_S;
    const enter = ease((t - (phrase.start - ENTER_S)) / ENTER_S);
    const exit = ease((t - leaveAt) / EXIT_S);
    if (t < phrase.start - ENTER_S || exit >= 1) return;
    out.push({ index, phrase, enter, exit });
  });
  return out;
}

/** Opacity of a live phrase. On a dark visualizer the old phrase fades softly as it moves up (live motion);
 *  over footage it disappears fast, or it reads as ghost text under the new line. */
export function phraseOpacity(enter: number, exit: number, onDark: boolean): number {
  if (onDark) return Math.min(enter, 1 - exit) ** 1.5;
  return Math.min(enter, Math.max(0, 1 - exit * 3) ** 2);
}

/** Beat pop strength at t: 1 on a beat, fading to 0 over PULSE_S; downbeats full, other beats 0.6. */
export function beatPulse(beats: number[], downbeats: number[], t: number): number {
  let best = 0;
  for (const b of beats) {
    const d = t - b;
    if (d < 0 || d > PULSE_S) continue;
    const weight = downbeats.some((x) => Math.abs(x - b) < 1e-3) ? 1 : 0.6;
    best = Math.max(best, weight * (1 - d / PULSE_S));
  }
  return best;
}
