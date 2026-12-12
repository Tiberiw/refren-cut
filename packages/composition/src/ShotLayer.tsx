import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, useCurrentFrame, useVideoConfig } from "remotion";
import { compose, coverScale, objectPosition, punchScale, transitionIn, type Transform } from "./timing";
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
  const t = compose({ scale: punchScale(tIn, shot.punch), rotateDeg: 0, translateX: 0, blurPx: 0, flashOpacity: 0 },
    transitionIn(shot.transition_in, tIn));
  return (
    <AbsoluteFill style={{ ...transformCss(t, width), transformOrigin: "50% 50%" }}>
      <OffthreadVideo
        src={src}
        muted
        trimBefore={Math.round(shot.footage_start * fps)}
        playbackRate={shot.speed}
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
      {shots.map((s) => {
        const from = Math.round(s.clip_t * fps);
        const to = Math.round((s.clip_t + s.length) * fps);
        const src = `${assetBase}/${s.footage}`;
        return (
          <Sequence key={s.id} from={from} durationInFrames={Math.max(1, to - from)} layout="none">
            <Shot shot={s} src={src} aspect={aspects[src] ?? 16 / 9} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
