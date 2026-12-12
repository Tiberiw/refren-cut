"use client";

import type { Project } from "@composition/types";
import { cn } from "@/lib/cn";
import { useEditor } from "@/lib/editor-store";

const SHORT: Record<string, string> = { punch_in: "PUNCH", flash: "FLASH", whip: "WHIP", shake: "SHAKE", build_zoom: "BUILD" };

/** FX row: one block per effect at its time; disabled types are dimmed. */
export function TrackFx({ project, pxPerSec }: { project: Project; pxPerSec: number }) {
  const selection = useEditor((s) => s.selection);
  const select = useEditor((s) => s.select);
  return (
    <div className="relative h-9" style={{ width: project.length * pxPerSec }}>
      {project.effects.map((e) => {
        const selected = selection.kind === "effect" && selection.id === e.id;
        const on = project.effects_enabled[e.type];
        return (
          <div key={e.id} role="button" aria-label={`Effect ${e.type} at ${e.t.toFixed(2)}s`}
               onClick={() => select({ kind: "effect", id: e.id })}
               className={cn("absolute top-1 bottom-1 overflow-hidden rounded bg-surface px-1 text-[9px] leading-7",
                             selected ? "z-10 border-2 border-yellow text-primary" : "border border-subtle text-muted",
                             !on && "opacity-40")}
               style={{ left: e.t * pxPerSec, width: Math.max(8, e.duration * pxPerSec) }}>
            {e.duration * pxPerSec > 34 ? SHORT[e.type] : ""}
          </div>
        );
      })}
    </div>
  );
}
