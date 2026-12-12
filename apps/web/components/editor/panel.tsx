"use client";

import type { ShotPlacement } from "@composition/types";
import type { ReactNode } from "react";
import { useEditor } from "@/lib/editor-store";

export function PanelSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2.5">
      <h3 className="text-[11px] font-semibold uppercase tracking-wider text-muted">{title}</h3>
      {children}
    </section>
  );
}

export function Hint({ children }: { children: ReactNode }) {
  return <p className="text-xs text-muted">{children}</p>;
}

/** The shot currently selected on the timeline, if any. */
export function useSelectedShot(): ShotPlacement | null {
  return useEditor((s) => (s.selection.kind === "shot"
    ? s.project?.shots.find((x) => x.id === s.selection.id) ?? null
    : null));
}

export const SMALL_BTN = "h-7 rounded-md bg-control px-2.5 text-xs text-primary transition hover:bg-subtle disabled:text-muted";
