"use client";

import type { Project } from "@composition/types";
import { type ComponentType, useEffect, useRef } from "react";
import { useEditor } from "@/lib/editor-store";
import { timecode } from "@/lib/format";
import { usePlayhead } from "@/lib/playhead";

/** The live preview. When Lane B's <Clip> composition is wired in, pass it as `Preview` (it receives
 *  the project and the playhead time); until then a light HTML stand-in shows the active shot and caption. */
export type PreviewProps = { project: Project; t: number; playing: boolean };

function StandIn({ project, t }: PreviewProps) {
  const shot = project.shots.find((s) => t >= s.clip_t && t < s.clip_t + s.length) ?? project.shots.at(-1);
  const line = project.captions.find((l) => l.words.length && t >= l.words[0].start - 0.15
                                       && t <= l.words[l.words.length - 1].end + 0.3);
  const cs = project.caption_style;
  return (
    <div className="absolute inset-0">
      {shot && (
        <div className="absolute left-3 top-3 rounded bg-void/70 px-2 py-1 text-[11px] text-muted">
          {shot.shot_ref} · {shot.footage.split("/").at(-1)} @ {shot.footage_start.toFixed(1)}s
        </div>
      )}
      {line && (
        <div className="absolute inset-x-4 flex flex-wrap justify-center gap-x-[0.25em] text-center uppercase"
             style={{ top: `${line.y * 100}%`, fontFamily: `"${cs.font}"`, fontSize: "clamp(14px, 2.2vh, 26px)" }}>
          {line.words.map((w, i) => (
            <span key={i} style={{ color: t >= w.start ? cs.highlight : cs.text,
                                   WebkitTextStroke: `1px ${cs.outline}`, paintOrder: "stroke fill" }}>
              {w.w}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/** Centre zone: 9:16 frame on void, transport and timecode underneath, optional TikTok safe-zone overlay. */
export function Stage({ Preview = StandIn, previewDrivesTime = false }:
  { Preview?: ComponentType<PreviewProps>; previewDrivesTime?: boolean }) {
  const project = useEditor((s) => s.project);
  const safeZone = useEditor((s) => s.safeZone);
  const setSafeZone = useEditor((s) => s.setSafeZone);
  const { t, playing, seek, setPlaying } = usePlayhead();
  const last = useRef<number | null>(null);
  const length = project?.length ?? 0;

  useEffect(() => {
    if (!playing || previewDrivesTime) {
      last.current = null;
      return;
    }
    let raf = 0;
    const step = (now: number) => {
      const prev = last.current ?? now;
      last.current = now;
      const next = usePlayhead.getState().t + (now - prev) / 1000;
      if (next >= length) {
        seek(length);
        setPlaying(false);
        return;
      }
      seek(next);
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [playing, length, seek, setPlaying, previewDrivesTime]);

  if (!project) return <div className="flex-1 bg-void" />;
  return (
    <section className="flex min-w-0 flex-1 flex-col items-center justify-center gap-3 bg-void p-4">
      <div style={{ aspectRatio: `${project.width} / ${project.height}` }}
           className={`relative max-h-full min-h-0 max-w-full overflow-hidden rounded-md border border-subtle bg-void ${
             project.width > project.height ? "w-full" : "h-full"}`}>
        <Preview project={project} t={t} playing={playing} />
        {safeZone && (
          <>
            <div className="absolute inset-x-0 bottom-0 h-[15%] bg-void/60" />
            <div className="absolute bottom-[15%] right-0 top-[35%] w-[12%] bg-void/60" />
          </>
        )}
      </div>
      <div className="flex items-center gap-4 text-sm">
        <button type="button" aria-label={playing ? "Pause" : "Play"}
                onClick={() => {
                  if (!playing && t >= length) seek(0);
                  setPlaying(!playing);
                }}
                className="grid h-8 w-8 place-items-center rounded-full bg-control text-primary hover:bg-subtle">
          {playing ? "❚❚" : "▶"}
        </button>
        <span className="tabular text-primary">
          {timecode(t, project.fps)} <span className="text-muted">/ {timecode(length, project.fps)}</span>
        </span>
        <button type="button" onClick={() => setSafeZone(!safeZone)} aria-pressed={safeZone}
                className={`rounded-md px-2 py-1 text-xs ${safeZone ? "bg-surface text-primary" : "text-muted"}`}>
          Safe zone
        </button>
      </div>
    </section>
  );
}
