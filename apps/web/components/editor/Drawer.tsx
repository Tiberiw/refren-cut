"use client";

import type { JobView } from "@/lib/api";
import { useEditor } from "@/lib/editor-store";
import { AdjustDrawer } from "./drawers/AdjustDrawer";
import { VisualDrawer } from "./drawers/VisualDrawer";
import { AudioDrawer } from "./drawers/AudioDrawer";
import { EffectsDrawer } from "./drawers/EffectsDrawer";
import { MediaDrawer } from "./drawers/MediaDrawer";
import { SpeedDrawer } from "./drawers/SpeedDrawer";
import { TextDrawer } from "./drawers/TextDrawer";
import { TransitionsDrawer } from "./drawers/TransitionsDrawer";
import { CaptionInspector } from "./inspector/CaptionInspector";
import { EffectInspector } from "./inspector/EffectInspector";
import { ShotInspector } from "./inspector/ShotInspector";

/** The drawer for the active rail item. */
export function Drawer({ job }: { job: JobView | null }) {
  const tool = useEditor((s) => s.tool);
  switch (tool) {
    case "media": return <MediaDrawer job={job} />;
    case "audio": return <AudioDrawer job={job} />;
    case "text": return <TextDrawer />;
    case "transitions": return <TransitionsDrawer />;
    case "effects": return <EffectsDrawer />;
    case "speed": return <SpeedDrawer />;
    case "adjust": return <AdjustDrawer job={job} />;
    case "visual": return <VisualDrawer />;
  }
}

/** Inspector contents for the current selection. */
export function SelectionInspector() {
  const kind = useEditor((s) => s.selection.kind);
  if (kind === "shot") return <ShotInspector />;
  if (kind === "caption") return <CaptionInspector />;
  if (kind === "effect") return <EffectInspector />;
  return null;
}
