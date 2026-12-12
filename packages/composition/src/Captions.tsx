// Karaoke captions: one row at a time; sung words (up to the active one) in `highlight`.
// Each draft has its own font, colours, size and case (all CAPS or all lowercase, never mixed).
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { fontEntry, useFont } from "./fonts";
import { activeLine, activeWordIndex, captionCase } from "./timing";
import type { CaptionLine, CaptionStyle } from "./types";

const OUTLINE_PX = 6.5; // at 1080 wide

export const Captions: React.FC<{ lines: CaptionLine[]; style: CaptionStyle; fontBase: string }> = ({ lines, style, fontBase }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  useFont(style.font, fontBase);
  const t = frame / fps;
  const i = activeLine(lines, t);
  if (i < 0) return null;
  const line = lines[i];
  const active = activeWordIndex(line, t);
  const k = (width / 1080) * (style.size_scale ?? 1);
  const entry = fontEntry(style.font);
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: "8%",
          width: "84%",
          top: line.y * height,
          transform: "translateY(-50%)",
          textAlign: "center",
          fontFamily: `"${entry.family}"`,
          fontSize: entry.size * k,
          lineHeight: 1.15,
          textTransform: captionCase(style),
          WebkitTextStroke: `${OUTLINE_PX * 2 * k}px ${style.outline}`,
          paintOrder: "stroke fill",
          overflowWrap: "break-word",
        }}
      >
        {line.words.map((w, j) => (
          <span key={j} style={{ color: j <= active ? style.highlight : style.text }}>
            {w.w}
            {j < line.words.length - 1 ? " " : ""}
          </span>
        ))}
      </div>
    </AbsoluteFill>
  );
};
