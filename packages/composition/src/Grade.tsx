// Colour look: CSS filter on the video layer, warm/cool tint, vignette, film grain. Captions sit above it.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { gradeTint } from "./timing";
import type { Adjustment } from "./types";

export const GradeOverlay: React.FC<{ adjustment: Adjustment; seed: number }> = ({ adjustment, seed }) => {
  const frame = useCurrentFrame();
  const tint = gradeTint(adjustment);
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {tint ? <AbsoluteFill style={{ backgroundColor: tint.color, opacity: tint.opacity, mixBlendMode: "soft-light" }} /> : null}
      {adjustment.vignette > 0 ? (
        <AbsoluteFill
          style={{
            background: `radial-gradient(ellipse at center, rgba(0,0,0,0) 50%, rgba(0,0,0,${(adjustment.vignette * 0.85).toFixed(3)}) 100%)`,
          }}
        />
      ) : null}
      {adjustment.grain > 0 ? (
        <AbsoluteFill style={{ opacity: adjustment.grain * 0.25, mixBlendMode: "overlay" }}>
          <svg width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
            <filter id={`grain-${frame}`}>
              <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={(seed * 997 + frame) % 10000} stitchTiles="stitch" />
              <feColorMatrix type="saturate" values="0" />
            </filter>
            <rect width="100%" height="100%" filter={`url(#grain-${frame})`} />
          </svg>
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
