"use client";

import type { ReactNode } from "react";
import { useEditor } from "@/lib/editor-store";

/** Right zone (320 px): context-sensitive controls for the selection (filled in by Task 21). */
export function Inspector({ children }: { children?: ReactNode }) {
  const selection = useEditor((s) => s.selection);
  return (
    <aside className="flex w-[320px] shrink-0 flex-col gap-4 overflow-y-auto border-l border-subtle bg-panel p-4">
      <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">
        {selection.kind ? `${selection.kind} · ${selection.id}` : "Inspector"}
      </h2>
      {selection.kind ? children : (
        <p className="text-xs text-muted">Select a shot, caption line or effect on the timeline to edit it.</p>
      )}
    </aside>
  );
}
