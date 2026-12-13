// Tuned parameters for the refraction rain (tasks/rain-refraction.md §5). Sizes in px at 1920 wide.
export interface RainPreset {
  primary: number; // primary teardrops (before the lyric-zone thinning)
  micro: number; // micro-condensation drops
  lyricZone: [number, number]; // the lyric column, fraction of the width
  lyricDensity: number; // share of primary drops kept inside the lyric zone (0.35-0.5 = 50-65% fewer)
  lyricStrength: number; // displacement multiplier over the lyric zone
  size: [number, number]; // primary drop width range, px
  movingShare: number; // share of primary drops sliding down
  slideV: number; // mean slide speed, frame heights per second
  slideW: number; // stick-and-slip rhythm, rad/s
  scale: number; // feDisplacementMap scale, px (spec: 8-18)
  defocus: number; // base-scene blur, px (damp glass)
}

export const RAIN: Record<"editorial" | "dense", RainPreset> = {
  editorial: { primary: 40, micro: 180, lyricZone: [0.08, 0.58], lyricDensity: 0.42, lyricStrength: 0.35,
               size: [20, 54], movingShare: 0.35, slideV: 0.06, slideW: 2.4, scale: 14, defocus: 1.2 },
  dense: { primary: 48, micro: 260, lyricZone: [0.08, 0.58], lyricDensity: 0.42, lyricStrength: 0.35,
           size: [14, 40], movingShare: 0.4, slideV: 0.07, slideW: 2.6, scale: 16, defocus: 1.2 },
};
