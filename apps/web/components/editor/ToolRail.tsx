"use client";

import { type ReactNode, useEffect } from "react";
import { cn } from "@/lib/cn";
import { type RailItem, useEditor } from "@/lib/editor-store";

export const RAIL: { id: RailItem; label: string; icon: string }[] = [
  { id: "media", label: "Media", icon: "▦" },
  { id: "audio", label: "Audio", icon: "♪" },
  { id: "text", label: "Text", icon: "T" },
  { id: "transitions", label: "Trans.", icon: "⇄" },
  { id: "effects", label: "Effects", icon: "✦" },
  { id: "speed", label: "Speed", icon: "⏩" },
  { id: "adjust", label: "Adjust", icon: "◐" },
  { id: "visual", label: "Visual", icon: "◇" },
];

const FOOTAGE_ONLY: RailItem[] = ["media", "transitions", "speed"];

/** The rail for a project: a visualizer reel (no shots) gets Visual and loses the footage tools. */
export function railFor(isVisualizer: boolean) {
  return RAIL.filter((r) => (isVisualizer ? !FOOTAGE_ONLY.includes(r.id) : r.id !== "visual"));
}

/** Left zone (280 px): vertical icon rail + the drawer for the active tool. */
export function ToolRail({ drawer }: { drawer: ReactNode }) {
  const tool = useEditor((s) => s.tool);
  const setTool = useEditor((s) => s.setTool);
  const isVisualizer = useEditor((s) => s.project?.visual?.mode === "visualizer");
  const rail = railFor(isVisualizer);
  useEffect(() => {
    if (!rail.some((r) => r.id === tool)) setTool(isVisualizer ? "visual" : "media");
  }, [rail, tool, setTool, isVisualizer]);
  return (
    <aside className="flex w-[280px] shrink-0 border-r border-subtle bg-panel">
      <nav className="flex w-16 shrink-0 flex-col gap-1 border-r border-subtle py-2">
        {rail.map((r) => (
          <button
            key={r.id}
            type="button"
            aria-pressed={tool === r.id}
            onClick={() => setTool(r.id)}
            className={cn(
              "relative mx-1 flex flex-col items-center gap-0.5 rounded-lg py-2 text-[10px] transition",
              tool === r.id ? "bg-surface text-primary" : "text-muted hover:text-primary",
            )}
          >
            {tool === r.id && <span className="absolute left-[-4px] top-2 bottom-2 w-[3px] rounded-full bg-purple" />}
            <span className="text-base leading-none">{r.icon}</span>
            {r.label}
          </button>
        ))}
      </nav>
      <div className="min-w-0 flex-1 overflow-y-auto p-3">{drawer}</div>
    </aside>
  );
}
