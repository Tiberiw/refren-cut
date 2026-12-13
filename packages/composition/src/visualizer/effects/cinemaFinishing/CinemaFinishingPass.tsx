// Passes C and D of tasks/cinema-finishing.md over the whole scene (pass B, halation, is drawn where the light is:
// see halationShadow for the lyrics and useBakedHighlight for the object):
//   C  luminance-aware grain: a hashed noise tile at a new offset every frame, in an overlay layer (midtones) and a
//      faint normal layer (the 25% floor that dithers the dark gradient against 8-bit banding)
//   D  vignette: colour × (1 - s·smoothstep(0.65, 1.35, aspect-corrected distance)), a gradient overlay
// Plain compositing, no per-pixel SVG filter chains (those cost ~1 s a frame on the CPU). Deterministic in frame.
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { type CinemaFinishingConfig, grainLayers, vignetteStops } from "./finishingConfig";
import { grainOffset, noiseTileBytes } from "./noise";
import { useBakedImage } from "./useBakedImage";

const TILE = 256;

export const CinemaFinishingPass: React.FC<{ config: CinemaFinishingConfig; children: React.ReactNode }> = (
  { config, children },
) => {
  const frame = useCurrentFrame();
  const { height } = useVideoConfig();
  const tile = useBakedImage(`grain-${TILE}`, TILE, TILE, () => noiseTileBytes(TILE, 1));
  const [ox, oy] = grainOffset(frame, TILE);
  const g = grainLayers(config.grain);
  const stops = vignetteStops(config.vignette.strength, height);
  const noise = (opacity: number, mode: React.CSSProperties["mixBlendMode"]) => (
    <AbsoluteFill style={{ pointerEvents: "none", opacity, mixBlendMode: mode, backgroundImage: `url(${tile})`,
                           backgroundRepeat: "repeat", backgroundPosition: `${-ox}px ${-oy}px`,
                           imageRendering: "pixelated" }} />
  );
  return (
    <AbsoluteFill style={{ isolation: "isolate" }}>
      {children}
      {tile && g.overlayOpacity > 0 ? noise(g.overlayOpacity, "overlay") : null}
      {tile && g.floorOpacity > 0 ? noise(g.floorOpacity, "normal") : null}
      {config.vignette.enabled ? (
        <AbsoluteFill style={{ pointerEvents: "none",
          background: `radial-gradient(circle ${stops[stops.length - 1].px}px at 50% 50%, ${
            stops.map((s) => `rgba(0,0,0,${s.alpha.toFixed(4)}) ${s.px.toFixed(1)}px`).join(", ")})` }} />
      ) : null}
    </AbsoluteFill>
  );
};
