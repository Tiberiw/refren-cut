// Karaoke captions: one row at a time; sung words (up to the active one) in `highlight`.
// Mixed sizes: the longest word(s) of a row big in the caption font, the others small in `small_font`.
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { fontEntry, useFont } from "./fonts";
import { activeLine, activeWordIndex, bigWords } from "./timing";
import type { CaptionLine, CaptionStyle } from "./types";

const OUTLINE_PX = 6.5; // at 1080 wide, for a big word; small words scale it down
const SMALL_FONT = "Poppins Medium";
const SMALL_SCALE = 0.55;

export const Captions: React.FC<{ lines: CaptionLine[]; style: CaptionStyle; fontBase: string }> = ({ lines, style, fontBase }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const smallFamily = style.small_font ?? SMALL_FONT;
  useFont(style.font, fontBase);
  useFont(smallFamily, fontBase);
  const t = frame / fps;
  const i = activeLine(lines, t);
  if (i < 0) return null;
  const line = lines[i];
  const active = activeWordIndex(line, t);
  const k = width / 1080;
  const big = fontEntry(style.font);
  const small = fontEntry(smallFamily);
  const bigPx = big.size * k;
  const smallPx = bigPx * (style.small_scale ?? SMALL_SCALE);
  const isBig = bigWords(line.words.map((w) => w.w));
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: "8%",
          width: "84%",
          top: line.y * height,
          transform: "translateY(-50%)",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "baseline",
          columnGap: `${0.22 * smallPx}px`,
          rowGap: 0,
          lineHeight: 1.1,
          textTransform: "uppercase",
          paintOrder: "stroke fill",
        }}
      >
        {line.words.map((w, j) => {
          const b = isBig[j];
          const px = b ? bigPx : smallPx;
          return (
            <span
              key={j}
              style={{
                fontFamily: `"${(b ? big : small).family}"`,
                fontSize: px,
                color: j <= active ? style.highlight : style.text,
                WebkitTextStroke: `${OUTLINE_PX * 2 * k * (px / bigPx)}px ${style.outline}`,
                paintOrder: "stroke fill",
                overflowWrap: "anywhere",
              }}
            >
              {w.w}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
