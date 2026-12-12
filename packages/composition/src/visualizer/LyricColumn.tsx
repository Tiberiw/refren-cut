// The 16:9 lyric column (tasks/visualizer.md): blocks of short stacked lines in the left zone (8-58%),
// revealed word by word and fragment by fragment, anchored (unrevealed text is laid out but invisible, so
// nothing reflows), held briefly, then cleared with a fast sideways wipe. Ad-libs: small, faint, bottom-centre.
import React, { useMemo } from "react";
import { useVideoConfig } from "remotion";
import { fontEntry } from "../fonts";
import type { Project } from "../types";
import { accentColor, fitSize } from "./fit";
import { impactWords } from "./lyrics";
import { blockState, buildBlocks } from "./reveal";
import { fragmentAlpha, fragmentStarts, TRAVEL } from "./glass";
import type { StylePreset } from "./styles";

const COLUMN_SCALE = 1.0; // calmer than the 9:16 lyrics: the lyrics lead, they don't shout
const ADLIB_SCALE = 0.5;

export const LyricColumn: React.FC<{ project: Project; style: StylePreset; t: number; pulse: number }> = (
  { project, style, t, pulse },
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
        const accent = accentColor(style, project.seed, i);
        const impact = impactWords(all.map((w) => w.w));
        let wi = 0;
        const base = b.adlib
          ? fontEntry(style.font).size * k * ADLIB_SCALE
          : fitSize(fontEntry(style.font).size * k * style.size * COLUMN_SCALE, all.map((w) => w.w), zoneW);
        const wipe = st.wipe; // sideways sweep: slides right, motion-blurs, fades
        const box: React.CSSProperties = b.adlib
          ? { position: "absolute", left: 0.2 * width, width: 0.6 * width, top: 0.8 * height, textAlign: "center",
              transform: "translateY(-50%)" }
          : { position: "absolute", left: zone.x * width, width: zoneW, top: zone.y * height, textAlign: "left",
              transform: "translateY(-50%)" };
        return (
          <div key={i} style={{
            ...box,
            transform: `${box.transform} translateX(${wipe * 0.25 * width}px)`,
            filter: wipe > 0 ? `blur(${wipe * 18 * k}px)` : undefined,
            opacity: (1 - wipe) * (b.adlib ? 0.55 : 1),
            fontFamily: `"${style.font}"`, fontSize: base, lineHeight: 1.12,
            textTransform: style.caps && !b.adlib ? "uppercase" : "lowercase",
            color: style.sung,
            textShadow: `0 0 ${18 * k}px rgba(255,255,255,${0.18 + 0.1 * pulse})`,
          }}>
            {b.lines.map((line, li) => (
              <div key={li} style={{ whiteSpace: "nowrap" }}>
                {line.map((w, j) => {
                  const isImpact = !b.adlib && impact[wi++];
                  const chars = Array.from(w.w);
                  const frags = fragmentStarts(w);
                  const colour = isImpact ? accent : style.sung;
                  const glow = isImpact && style.glow ? `0 0 ${style.glow * k}px ${accent}` : undefined;
                  const font = isImpact && style.impactFont !== style.font ? style.impactFont : style.font;
                  return (
                    <span key={j} style={{ fontFamily: `"${font}"`, color: colour, textShadow: glow,
                                           textTransform: font !== style.font ? "none" : undefined }}>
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
          </div>
        );
      })}
    </>
  );
};
