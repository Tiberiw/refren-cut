"use client";

import { toggleEffectType } from "@composition/edits";
import type { EffectType, Style } from "@composition/types";
import { useState } from "react";
import { ConfirmDialog } from "@/components/ds/ConfirmDialog";
import { Pill } from "@/components/ds/Pill";
import { Toggle } from "@/components/ds/Toggle";
import { useEditor } from "@/lib/editor-store";
import { Hint, PanelSection } from "../panel";

const STYLES: { id: Style; label: string; hint: string }[] = [
  { id: "calm", label: "Calm", hint: "cut every 2 bars" },
  { id: "normal", label: "Normal", hint: "every bar in the chorus" },
  { id: "hype", label: "Hype", hint: "half bars in the chorus" },
];
const TYPES: { id: EffectType; label: string }[] = [
  { id: "punch_in", label: "Punch-in" }, { id: "flash", label: "Flash" }, { id: "whip", label: "Whip" },
  { id: "shake", label: "Shake" }, { id: "build_zoom", label: "Build zoom" },
];

/** Style (server rebuild of cuts + effects; asks first over hand edits) and effects on/off per type. */
export function EffectsDrawer() {
  const project = useEditor((s) => s.project);
  const handEdited = useEditor((s) => s.past.length > 0 || s.project?.meta.edited_by === "human");
  const apply = useEditor((s) => s.apply);
  const runAction = useEditor((s) => s.runAction);
  const busy = useEditor((s) => s.busy);
  const [pending, setPending] = useState<Style | null>(null);
  if (!project) return null;

  const choose = (style: Style) => {
    if (style === project.style) return;
    if (handEdited) setPending(style);
    else void runAction("set_style", style);
  };

  return (
    <div className="flex flex-col gap-5">
      <PanelSection title="Style">
        <div className="flex flex-wrap gap-1.5">
          {STYLES.map((s) => (
            <Pill key={s.id} active={project.style === s.id} disabled={busy} onClick={() => choose(s.id)}>{s.label}</Pill>
          ))}
        </div>
        <Hint>{STYLES.find((s) => s.id === project.style)?.hint}. Changing style re-cuts the clip on the beat.</Hint>
      </PanelSection>
      <PanelSection title="Effects">
        {TYPES.map((t) => (
          <div key={t.id} className="flex items-center justify-between">
            <span className="text-xs text-primary">{t.label}</span>
            <Toggle on={project.effects_enabled[t.id]} label={t.label}
                    onChange={(on) => apply((p) => toggleEffectType(p, t.id, on))} />
          </div>
        ))}
      </PanelSection>
      {pending && (
        <ConfirmDialog
          title="Change style?"
          message="This replaces your hand edits to cuts and effects."
          confirmLabel="Change style"
          onCancel={() => setPending(null)}
          onConfirm={() => {
            const style = pending;
            setPending(null);
            void runAction("set_style", style);
          }}
        />
      )}
    </div>
  );
}
