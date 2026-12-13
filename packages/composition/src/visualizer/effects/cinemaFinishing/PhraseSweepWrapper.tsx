// Pass A (tasks/cinema-finishing.md §3.1), DOM/SVG form: an exiting lyric block slides left with a velocity-coupled
// horizontal blur and a micro-chromatic split (red ahead, blue behind). Only the exiting block gets the filter.
import React from "react";
import type { CinemaFinishingConfig } from "./finishingConfig";
import { phraseSweep } from "./finishingConfig";

const ONLY = { r: "1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0", g: "0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0",
               b: "0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" };

export const PhraseSweepWrapper: React.FC<{
  id: string; wipe: number; config: CinemaFinishingConfig["phraseSweep"]; k: number; style: React.CSSProperties;
  children: React.ReactNode;
}> = ({ id, wipe, config, k, style, children }) => {
  const s = phraseSweep(wipe, config);
  const moving = s.blurPx > 0.01 || s.chromaPx > 0.01;
  return (
    <div style={{ ...style, transform: `${style.transform ?? ""} translateX(${s.dxPx * k}px)`.trim(),
                  opacity: (Number(style.opacity ?? 1)) * s.opacity, filter: moving ? `url(#${id})` : undefined }}>
      {moving ? (
        <svg width="0" height="0" style={{ position: "absolute" }}>
          <filter id={id} x="-10%" y="-10%" width="120%" height="120%" colorInterpolationFilters="sRGB">
            <feGaussianBlur in="SourceGraphic" stdDeviation={`${s.blurPx * k} 0`} result="bl" />
            <feColorMatrix in="bl" type="matrix" values={ONLY.r} result="r0" />
            <feOffset in="r0" dx={-s.chromaPx * k} result="r" />
            <feColorMatrix in="bl" type="matrix" values={ONLY.g} result="g" />
            <feColorMatrix in="bl" type="matrix" values={ONLY.b} result="b0" />
            <feOffset in="b0" dx={s.chromaPx * k} result="b" />
            <feBlend in="r" in2="g" mode="screen" result="rg" />
            <feBlend in="rg" in2="b" mode="screen" />
          </filter>
        </svg>
      ) : null}
      {children}
    </div>
  );
};
