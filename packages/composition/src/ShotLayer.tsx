import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, cancelRender, useCurrentFrame, useRemotionEnvironment, useVideoConfig } from "remotion";
import { retryableFetchError } from "./errors";
import { coverScale, fadeOpacity, objectPosition, shotEntry, shotSequence, type Transform } from "./timing";
import type { ShotPlacement } from "./types";

export function transformCss(t: Transform, width: number): React.CSSProperties {
  return {
    transform: `translateX(${t.translateX * width}px) scale(${t.scale * coverScale(t.translateX)}) rotate(${t.rotateDeg}deg)`,
    filter: t.blurPx > 0.05 ? `blur(${(t.blurPx * width) / 1080}px)` : undefined,
  };
}

const Shot: React.FC<{ shot: ShotPlacement; src: string; aspect: number }> = ({ shot, src, aspect }) => {
  const frame = useCurrentFrame(); // local to the Sequence
  const { fps, width } = useVideoConfig();
  const tIn = frame / fps;
  const t = shotEntry(shot.transition_in, shot.punch, tIn);
  const { isRendering } = useRemotionEnvironment();
  return (
    <AbsoluteFill style={{ ...transformCss(t, width), transformOrigin: "50% 50%",
                           opacity: fadeOpacity(shot.transition_in, tIn) }}>
      <OffthreadVideo
        src={src}
        muted
        trimBefore={Math.round(shot.footage_start * fps)}
        playbackRate={shot.speed}
        onError={isRendering ? (e) => cancelRender(retryableFetchError(e)) : undefined}
        style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: objectPosition(shot.crop_x, shot.crop_y, aspect) }}
      />
      {t.flashOpacity > 0 ? <AbsoluteFill style={{ backgroundColor: "white", opacity: t.flashOpacity }} /> : null}
    </AbsoluteFill>
  );
};

export const ShotLayer: React.FC<{ shots: ShotPlacement[]; assetBase: string; aspects: Record<string, number> }> = ({
  shots,
  assetBase,
  aspects,
}) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      {shots.map((s, i) => {
        const src = `${assetBase}/${s.footage}`;
        const underNextFade = shots[i + 1]?.transition_in === "fade";
        return (
          <Sequence key={s.id} {...shotSequence(s, fps, underNextFade)}>
            <Shot shot={s} src={src} aspect={aspects[src] ?? 16 / 9} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
