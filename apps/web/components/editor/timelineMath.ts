/** Signed number of beats strictly passed when a cut is dragged from `from` to `to`. */
export function beatsCrossed(from: number, to: number, beats: number[]): number {
  const eps = 1e-6;
  if (to > from) return beats.filter((b) => b > from + eps && b <= to + eps).length;
  return -beats.filter((b) => b < from - eps && b >= to - eps).length;
}

/** The song's peaks that fall inside the clip window [songStart, songStart + length). */
export function clipPeaks(peaks: number[], songDuration: number, songStart: number, length: number): number[] {
  if (!peaks.length || songDuration <= 0) return [];
  const perSec = peaks.length / songDuration;
  return peaks.slice(Math.floor(songStart * perSec), Math.floor((songStart + length) * perSec));
}
