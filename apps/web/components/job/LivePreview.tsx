"use client";

import { Clip } from "@composition/Clip";
import type { Project } from "@composition/types";
import { Player, type PlayerRef } from "@remotion/player";
import { useEffect, useRef, useState } from "react";
import { API_BASE, getProject } from "@/lib/api";

type Props = {
  jobId: string;
  clipId: string;
  version: number; // refetch when a newer edit lands
  onPausedAt?: (clipId: string, t: number | null) => void;
};

/** An edited clip, played live from its project.json in the Remotion Player (the same composition the MP4 is
 *  rendered with), so a change shows at once while the MP4 renders in the background. */
export function LivePreview({ jobId, clipId, version, onPausedAt }: Props) {
  const [project, setProject] = useState<Project | null>(null);
  const ref = useRef<PlayerRef>(null);

  useEffect(() => {
    let live = true;
    getProject(jobId, clipId).then((p) => live && setProject(p)).catch(() => undefined);
    return () => {
      live = false;
    };
  }, [jobId, clipId, version]);

  useEffect(() => {
    const p = ref.current;
    if (!p || !project) return;
    const onPause = () => onPausedAt?.(clipId, p.getCurrentFrame() / project.fps);
    const onPlay = () => onPausedAt?.(clipId, null);
    p.addEventListener("pause", onPause);
    p.addEventListener("play", onPlay);
    return () => {
      p.removeEventListener("pause", onPause);
      p.removeEventListener("play", onPlay);
    };
  }, [project, clipId, onPausedAt]);

  if (!project) return <div className="grid h-full place-items-center text-xs text-muted">Loading the edit…</div>;
  return (
    <Player
      ref={ref}
      component={Clip}
      inputProps={{ project, assetBase: `${API_BASE}/files/${jobId}`, fontBase: `${API_BASE}/fonts` }}
      durationInFrames={Math.max(1, Math.round(project.length * project.fps))}
      compositionWidth={project.width}
      compositionHeight={project.height}
      fps={project.fps}
      controls
      style={{ width: "100%", height: "100%" }}
      acknowledgeRemotionLicense
    />
  );
}
