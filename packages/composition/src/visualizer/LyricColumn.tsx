// The 16:9 lyric column (tasks/visualizer.md): blocks of short stacked lines in the left zone (8-58%),
// revealed word by word and fragment by fragment, anchored (unrevealed text is laid out but invisible, so
// nothing reflows), held briefly, then cleared with the directional phrase sweep (tasks/cinema-finishing.md §3.1).
// Ad-libs: small, faint, bottom-centre.
import React, { useMemo } from "react";
import { useVideoConfig } from "remotion";
import { fontEntry } from "../fonts";
import type { Project } from "../types";
import { accentColor, fitSize } from "./fit";
import { blockState, buildBlocks } from "./reveal";
import { accentIndex, fragmentAlpha, fragmentStarts, TRAVEL } from "./glass";
import { type CinemaFinishingConfig, FINISHING } from "./effects/cinemaFinishing/finishingConfig";
import { PhraseSweepWrapper } from "./effects/cinemaFinishing/PhraseSweepWrapper";
import type { StylePreset } from "./styles";

const COLUMN_SCALE = 1.0; // calmer than the 9:16 lyrics: the lyrics lead, they don't shout
const ADLIB_SCALE = 0.5;

/** How the one accented word of a phrase looks (a cursive font; neon with a glow, or off-white). */
export interface AccentLook { font: string; color: string; glow: string | null; scale: number }

export const LyricColumn: React.FC<{ project: Project; style: StylePreset; t: number; pulse: number;
                                     accent?: AccentLook; tracking?: string;
                                     sweep?: CinemaFinishingConfig["phraseSweep"]; haloShadow?: string;
                                     floor?: number }> = (
  { project, style, t, pulse, accent, tracking, sweep = FINISHING.editorial.phraseSweep, haloShadow, floor },
) => {
  const { width, height } = useVideoConfig();
  const blocks = useMemo(() => buildBlocks(project.captions), [project.captions]);
  const zone = style.zone.landscape;
  const k = Math.min(width, height) / 1080;
  const zoneW = zone.w * width;
  return (
    <>
      {blocks.map((b, i) => {
        const st = blockState(blocks, i, t);
        if (st.phase === "hidden" || st.phase === "gone") return null;
        const all = b.lines.flat();
        const peak = accentIndex(all.map((w) => w.w)); // at most one emotional peak word per phrase
        const look: AccentLook = accent ?? { font: style.impactFont, color: accentColor(style, project.seed, i),
                                             glow: style.glow ? accentColor(style, project.seed, i) : null, scale: 1 };
        let wi = 0;
        const base = b.adlib
          ? fontEntry(style.font).size * k * ADLIB_SCALE
          : fitSize(fontEntry(style.font).size * k * style.size * COLUMN_SCALE, all.map((w) => w.w), zoneW);
        // with a floor, blocks stand on it (bottom edge at `floor`) so the scene's reflection mirrors them, and
        // ad-libs move to the top centre, off the mirror line
        const box: React.CSSProperties = b.adlib
          ? { position: "absolute", left: 0.2 * width, width: 0.6 * width, top: (floor ? 0.12 : 0.8) * height,
              textAlign: "center", transform: "translateY(-50%)" }
          : { position: "absolute", left: zone.x * width, width: zoneW, top: (floor ?? zone.y) * height, textAlign: "left",
              transform: floor ? "translateY(-100%)" : "translateY(-50%)" };
        return (
          <PhraseSweepWrapper key={i} id={`sweep-${project.seed}-${i}`} wipe={st.wipe} config={sweep} k={k} style={{
            ...box,
            opacity: b.adlib ? 0.55 : 1,
            letterSpacing: tracking,
            fontFamily: `"${style.font}"`, fontSize: base, lineHeight: 1.12,
            textTransform: style.caps && !b.adlib ? "uppercase" : "lowercase",
            color: style.sung,
            // the halation pass (core + wide glow) replaces this flat glow where it runs
            textShadow: haloShadow ?? `0 0 ${18 * k}px rgba(255,255,255,${0.18 + 0.1 * pulse})`,
          }}>
            {b.lines.map((line, li) => (
              <div key={li} style={{ whiteSpace: "nowrap" }}>
                {line.map((w, j) => {
                  const isImpact = !b.adlib && wi++ === peak;
                  const chars = Array.from(w.w);
                  const frags = fragmentStarts(w);
                  const colour = isImpact ? look.color : style.sung;
                  const glow = isImpact && look.glow ? `0 0 ${14 * k}px ${look.glow}, 0 0 ${30 * k}px ${look.glow}` : undefined;
                  const font = isImpact ? look.font : style.font;
                  return (
                    <span key={j} style={{ fontFamily: `"${font}"`, color: colour, textShadow: glow,
                                           textTransform: font !== style.font ? "none" : undefined,
                                           fontSize: isImpact && look.scale !== 1 ? `${look.scale}em` : undefined,
                                           letterSpacing: isImpact ? "normal" : undefined }}>
                      {frags.map((f, fi) => {
                        // every fragment fades in fast and slides a few pixels into place; not yet sung = laid out
                        // but invisible, so nothing reflows
                        const from = fi === 0 ? 0 : frags[fi - 1].chars;
                        const a = fragmentAlpha(t, f.at);
                        return (
                          <span key={fi} style={{ display: "inline-block", opacity: a,
                                                  transform: `translateY(${(1 - a) * TRAVEL * height}px)` }}>
                            {chars.slice(from, f.chars).join("")}
                          </span>
                        );
                      })}
                      {j < line.length - 1 ? " " : ""}
                    </span>
                  );
                })}
              </div>
            ))}
          </PhraseSweepWrapper>
        );
      })}
    </>
  );
};
