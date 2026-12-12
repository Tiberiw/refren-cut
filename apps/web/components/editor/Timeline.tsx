"use client";

import { useState } from "react";
import { Slider } from "@/components/ds/Slider";
import { Toggle } from "@/components/ds/Toggle";
import type { JobView } from "@/lib/api";
import { useEditor } from "@/lib/editor-store";
import { timecode } from "@/lib/format";
import { usePlayhead } from "@/lib/playhead";
import { TimelineRuler } from "./TimelineRuler";
import { TrackAudio } from "./TrackAudio";
import { TrackFx } from "./TrackFx";
import { TrackText } from "./TrackText";
import { TrackVideo } from "./TrackVideo";

const LABEL_W = 64;

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex border-b border-subtle">
      <div className="sticky left-0 z-20 flex shrink-0 items-center bg-panel px-3 text-[10px] font-semibold
                      tracking-wider text-muted" style={{ width: LABEL_W }}>
        {label}
      </div>
      {children}
    </div>
  );
}

/** Bottom zone (260 px): toolbar (transport, magnet, zoom), ruler and the VIDEO / TEXT / FX / AUDIO rows,
 *  with a 1.5 px blue playhead topped by a yellow cap. */
export function Timeline({ song }: { song: JobView["song"] }) {
  const project = useEditor((s) => s.project);
  const snap = useEditor((s) => s.snap);
  const setSnap = useEditor((s) => s.setSnap);
  const { t, playing, seek, setPlaying } = usePlayhead();
  const [pxPerSec, setPxPerSec] = useState(40);
  if (!project) return <div className="h-[260px] shrink-0 border-t border-subtle bg-panel" />;
  const width = project.length * pxPerSec;
  const scrub = (v: number) => seek(Math.min(project.length, Math.max(0, v)));

  return (
    <section className="flex h-[260px] shrink-0 flex-col border-t border-subtle bg-panel">
      <div className="flex h-10 shrink-0 items-center gap-4 border-b border-subtle px-3">
        <button type="button" aria-label={playing ? "Pause" : "Play"} onClick={() => setPlaying(!playing)}
                className="grid h-7 w-7 place-items-center rounded-full bg-control text-xs text-primary hover:bg-subtle">
          {playing ? "❚❚" : "▶"}
        </button>
        <span className="tabular text-xs text-primary">{timecode(t, project.fps)}</span>
        <div className="ml-auto flex items-center gap-4">
          <Toggle on={snap} onChange={setSnap} label="Magnet (snap to beats)" showLabel />
          <div className="w-40">
            <Slider label="Zoom" value={pxPerSec} min={15} max={200} step={5} onChange={setPxPerSec}
                    format={(v) => `${v}px/s`} />
          </div>
        </div>
      </div>
      <div className="relative min-h-0 flex-1 overflow-auto">
        <div className="relative" style={{ width: width + LABEL_W + 40 }}>
          <div className="flex">
            <div className="sticky left-0 z-20 shrink-0 bg-panel" style={{ width: LABEL_W }} />
            <TimelineRuler length={project.length} pxPerSec={pxPerSec} onScrub={scrub} />
          </div>
          <Row label="VIDEO"><TrackVideo project={project} pxPerSec={pxPerSec} /></Row>
          <Row label="TEXT"><TrackText project={project} pxPerSec={pxPerSec} /></Row>
          <Row label="FX"><TrackFx project={project} pxPerSec={pxPerSec} /></Row>
          <Row label="AUDIO"><TrackAudio project={project} pxPerSec={pxPerSec} song={song} /></Row>
          <div className="pointer-events-none absolute inset-y-0 z-30" style={{ left: LABEL_W + t * pxPerSec }}>
            <div className="absolute -left-[5px] top-0 h-3 w-[11px] rounded-b-sm bg-yellow" />
            <div className="absolute inset-y-0 -left-px w-[1.5px] bg-blue" />
          </div>
        </div>
      </div>
    </section>
  );
}
