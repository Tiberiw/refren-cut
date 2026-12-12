"use client";

import { nudgeCut } from "@composition/edits";
import type { Project } from "@composition/types";
import { useState } from "react";
import { cn } from "@/lib/cn";
import { useEditor } from "@/lib/editor-store";
import { beatsCrossed } from "./timelineMath";

type Drag = { cutIndex: number; from: number; to: number; startX: number };

/** VIDEO row: one block per shot. Selected = 2 px yellow frame + yellow trim handles; dragging a handle moves
 *  that cut one beat per beat crossed (one undo step per drag). */
export function TrackVideo({ project, pxPerSec }: { project: Project; pxPerSec: number }) {
  const selection = useEditor((s) => s.selection);
  const select = useEditor((s) => s.select);
  const apply = useEditor((s) => s.apply);
  const snap = useEditor((s) => s.snap);
  const [drag, setDrag] = useState<Drag | null>(null);

  function startDrag(e: React.PointerEvent, cutIndex: number) {
    e.stopPropagation();
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
    const cut = project.shots[cutIndex + 1].clip_t;
    setDrag({ cutIndex, from: cut, to: cut, startX: e.clientX });
  }

  function endDrag() {
    if (!drag) return;
    const n = beatsCrossed(drag.from, drag.to, project.markers.beats);
    const { cutIndex } = drag;
    setDrag(null);
    if (n === 0) return;
    apply((p) => {
      let out = p;
      for (let i = 0; i < Math.abs(n); i++) out = nudgeCut(out, cutIndex, n > 0 ? 1 : -1, snap);
      return out;
    });
  }

  return (
    <div className="relative h-14" style={{ width: project.length * pxPerSec }}
         onPointerMove={(e) => drag && setDrag({ ...drag, to: drag.from + (e.clientX - drag.startX) / pxPerSec })}
         onPointerUp={endDrag}>
      {project.shots.map((s, i) => {
        const selected = selection.kind === "shot" && selection.id === s.id;
        return (
          <div
            key={s.id}
            role="button"
            aria-label={`Shot ${s.shot_ref}`}
            onClick={() => select({ kind: "shot", id: s.id })}
            className={cn(
              "absolute top-1 bottom-1 overflow-hidden rounded-md bg-surface px-2 py-1 text-[10px]",
              selected ? "z-10 border-2 border-yellow text-primary" : "border border-subtle text-muted",
            )}
            style={{ left: s.clip_t * pxPerSec, width: Math.max(2, s.length * pxPerSec - 2) }}
          >
            <span className="block truncate">{s.shot_ref}</span>
            <span className="tabular block truncate">{s.length.toFixed(2)}s{s.speed !== 1 && ` · ${s.speed}×`}</span>
            {selected && i > 0 && (
              <span aria-label="Trim start" onPointerDown={(e) => startDrag(e, i - 1)}
                    className="absolute inset-y-0 left-0 w-2 cursor-ew-resize bg-yellow" />
            )}
            {selected && i < project.shots.length - 1 && (
              <span aria-label="Trim end" onPointerDown={(e) => startDrag(e, i)}
                    className="absolute inset-y-0 right-0 w-2 cursor-ew-resize bg-yellow" />
            )}
          </div>
        );
      })}
      {drag && (
        <div className="pointer-events-none absolute inset-y-0 z-20 w-0.5 bg-yellow"
             style={{ left: Math.max(0, drag.to) * pxPerSec }} />
      )}
    </div>
  );
}
