"use client";

import { deleteEffect, setEffect } from "@composition/edits";
import { LIMITS } from "@composition/limits";
import { Slider } from "@/components/ds/Slider";
import { useEditor } from "@/lib/editor-store";
import { PanelSection, SMALL_BTN } from "../panel";

/** Selected effect: intensity, duration (within its type's range), delete. */
export function EffectInspector() {
  const effect = useEditor((s) => (s.selection.kind === "effect"
    ? s.project?.effects.find((e) => e.id === s.selection.id) ?? null : null));
  const apply = useEditor((s) => s.apply);
  const select = useEditor((s) => s.select);
  if (!effect) return null;
  const [lo, hi] = LIMITS.effect_duration[effect.type];
  return (
    <PanelSection title={`${effect.type.replace("_", " ")} at ${effect.t.toFixed(2)}s`}>
      <Slider label="Intensity" value={effect.intensity} min={LIMITS.intensity[0]} max={LIMITS.intensity[1]} step={0.05}
              format={(v) => `${Math.round(v * 100)}%`} showValue
              onChange={(v) => apply((p) => setEffect(p, effect.id, { intensity: v }))} />
      {hi > lo && (
        <Slider label="Duration" value={effect.duration} min={lo} max={hi} step={0.05}
                format={(v) => `${v.toFixed(2)}s`} showValue
                onChange={(v) => apply((p) => setEffect(p, effect.id, { duration: v }))} />
      )}
      <button type="button" className={SMALL_BTN}
              onClick={() => {
                apply((p) => deleteEffect(p, effect.id));
                select({ kind: null, id: null });
              }}>
        Delete effect
      </button>
    </PanelSection>
  );
}
