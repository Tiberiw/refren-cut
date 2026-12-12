"use client";

import type { Project } from "@composition/types";
import { cn } from "@/lib/cn";
import { useEditor } from "@/lib/editor-store";

/** TEXT row: one block per caption line, from its first word's start to its last word's end. */
export function TrackText({ project, pxPerSec }: { project: Project; pxPerSec: number }) {
  const selection = useEditor((s) => s.selection);
  const select = useEditor((s) => s.select);
  return (
    <div className="relative h-9" style={{ width: project.length * pxPerSec }}>
      {project.captions.filter((l) => l.words.length).map((l) => {
        const start = l.words[0].start;
        const end = l.words[l.words.length - 1].end;
        const selected = selection.kind === "caption" && selection.id === l.id;
        return (
          <div key={l.id} role="button" aria-label={`Caption ${l.words.map((w) => w.w).join(" ")}`}
               onClick={() => select({ kind: "caption", id: l.id })}
               className={cn("absolute top-1 bottom-1 truncate rounded-md bg-surface px-1.5 text-[10px] leading-7",
                             selected ? "z-10 border-2 border-yellow text-primary" : "border border-subtle text-muted")}
               style={{ left: start * pxPerSec, width: Math.max(4, (end - start) * pxPerSec) }}>
            {l.words.map((w) => w.w).join(" ")}
          </div>
        );
      })}
    </div>
  );
}
