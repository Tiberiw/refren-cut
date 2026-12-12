"use client";

import { swapShot } from "@composition/edits";
import { useState } from "react";
import { Pill } from "@/components/ds/Pill";
import type { JobView } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useEditor } from "@/lib/editor-store";
import { Hint, PanelSection, useSelectedShot } from "../panel";

/** proxies/<stem>.mp4 for a footage file name (proxies are always .mp4). */
export function proxyPath(footage: string): string {
  return `proxies/${footage.replace(/\.[^.]+$/, "")}.mp4`;
}

/** The job's shots, best first, filterable by Gemini tag. Click = swap into the selected slot. */
export function MediaDrawer({ job }: { job: JobView | null }) {
  const project = useEditor((s) => s.project);
  const apply = useEditor((s) => s.apply);
  const selected = useSelectedShot();
  const [tag, setTag] = useState<string | null>(null);
  if (!job || !project) return <Hint>Loading shots…</Hint>;

  const tags = [...new Set(job.shots.flatMap((s) => s.tags))].sort();
  const shots = job.shots.filter((s) => !tag || s.tags.includes(tag)).sort((a, b) => b.score - a.score);
  const used = new Set(project.shots.map((s) => s.shot_ref));

  function swap(shot: JobView["shots"][number]) {
    if (!selected) return;
    const footage = proxyPath(shot.footage);
    const known = project!.shots.find((s) => s.footage === footage)?.footage_duration;
    apply((p) => swapShot(p, selected.id, { shot_ref: shot.id, footage, start: shot.start, end: shot.end,
                                            footage_duration: known }));
  }

  return (
    <PanelSection title="Media">
      <div className="flex flex-wrap gap-1.5">
        <Pill active={tag === null} onClick={() => setTag(null)}>All</Pill>
        {tags.map((t) => <Pill key={t} active={tag === t} onClick={() => setTag(t)}>{t}</Pill>)}
      </div>
      <Hint>{selected ? `Click a shot to put it in place of ${selected.shot_ref}.` : "Select a shot on the timeline to swap it."}</Hint>
      <div className="grid grid-cols-2 gap-2">
        {shots.map((s) => {
          const inClip = used.has(s.id);
          return (
            <button key={s.id} type="button" data-testid="media-shot" data-shot={s.id}
                    aria-label={`${s.id} ${s.tags.join(" ")}`} onClick={() => !inClip && swap(s)}
                    disabled={!selected}
                    className={cn("relative flex flex-col overflow-hidden rounded-md border bg-surface text-left",
                                  selected && !inClip ? "border-subtle hover:border-purple" : "border-subtle",
                                  inClip && "opacity-50")}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={s.thumb_url} alt="" className="aspect-video w-full object-cover" />
              <span className="flex items-center justify-between px-1.5 py-1 text-[10px] text-muted">
                <span className="truncate">{s.id}</span>
                <span className="tabular">{inClip ? "in clip" : s.score.toFixed(2)}</span>
              </span>
            </button>
          );
        })}
      </div>
    </PanelSection>
  );
}
