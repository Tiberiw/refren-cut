"use client";

import type { Project } from "@composition/types";
import type { JobView } from "@/lib/api";
import { clipPeaks } from "./timelineMath";

/** AUDIO row: the song's waveform for this clip's window (purple), beat dots (yellow), section labels. */
export function TrackAudio({ project, pxPerSec, song }: { project: Project; pxPerSec: number; song: JobView["song"] }) {
  const peaks = song ? clipPeaks(song.peaks, song.duration, project.song_start, project.length) : [];
  const width = project.length * pxPerSec;
  const bar = peaks.length ? width / peaks.length : 0;
  return (
    <div className="relative h-16 overflow-hidden" style={{ width }}>
      {project.markers.sections.map((s, i) => (
        <span key={i} className="absolute top-0.5 truncate px-1 text-[9px] uppercase tracking-wider text-muted"
              style={{ left: Math.max(0, s.start) * pxPerSec, maxWidth: (s.end - Math.max(0, s.start)) * pxPerSec }}>
          {s.label}
        </span>
      ))}
      <div className="absolute inset-x-0 bottom-1 top-3 flex items-center">
        {peaks.map((p, i) => (
          <span key={i} className="absolute rounded-sm bg-waveform"
                style={{ left: i * bar, width: Math.max(1, bar * 0.7), height: `${Math.max(6, p * 100)}%` }} />
        ))}
      </div>
      {project.markers.beats.filter((b) => b >= 0 && b <= project.length).map((b, i) => (
        <span key={i} className="absolute h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-yellow"
              style={{ left: b * pxPerSec, top: "calc(50% + 4px)" }} />
      ))}
      {!peaks.length && (
        <span className="absolute left-2 top-1/2 text-[10px] text-muted">song.wav</span>
      )}
    </div>
  );
}
