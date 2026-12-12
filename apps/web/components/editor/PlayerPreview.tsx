"use client";

import { Clip } from "@composition/Clip";
import { Player, type PlayerRef } from "@remotion/player";
import { useEffect, useRef } from "react";
import { API_BASE } from "@/lib/api";
import { usePlayhead } from "@/lib/playhead";
import { seekTarget } from "@/lib/playerSync";
import type { PreviewProps } from "./Stage";

/** The real preview: Lane B's <Clip> composition in the Remotion Player, the same code the MP4 is
 *  rendered with. While playing, the Player's clock drives the editor's playhead. */
export function PlayerPreview({ project, t, playing }: PreviewProps) {
  const ref = useRef<PlayerRef>(null);
  const fps = project.fps;

  useEffect(() => {
    const p = ref.current;
    if (!p) return;
    if (playing && !p.isPlaying()) p.play();
    if (!playing && p.isPlaying()) p.pause();
  }, [playing]);

  useEffect(() => {
    const p = ref.current;
    if (!p) return;
    const target = seekTarget({ playerFrame: p.getCurrentFrame(), t, fps, playing });
    if (target !== null) p.seekTo(target);
  }, [t, fps, playing]);

  useEffect(() => {
    const p = ref.current;
    if (!p) return;
    const onFrame = (e: { detail: { frame: number } }) => {
      const ph = usePlayhead.getState();
      if (ph.playing) ph.seek(e.detail.frame / fps);
    };
    const onEnded = () => usePlayhead.getState().setPlaying(false);
    p.addEventListener("frameupdate", onFrame);
    p.addEventListener("ended", onEnded);
    return () => {
      p.removeEventListener("frameupdate", onFrame);
      p.removeEventListener("ended", onEnded);
    };
  }, [fps]);

  return (
    <Player
      ref={ref}
      component={Clip}
      inputProps={{ project, assetBase: `${API_BASE}/files/${project.job_id}`, fontBase: `${API_BASE}/fonts` }}
      durationInFrames={Math.max(1, Math.round(project.length * fps))}
      compositionWidth={project.width}
      compositionHeight={project.height}
      fps={fps}
      style={{ width: "100%", height: "100%" }}
      acknowledgeRemotionLicense
    />
  );
}
