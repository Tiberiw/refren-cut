"use client";

import { setAdjustment, setLook } from "@composition/edits";
import { LIMITS } from "@composition/limits";
import type { Adjustment, LookId } from "@composition/types";
import { Pill } from "@/components/ds/Pill";
import { Slider } from "@/components/ds/Slider";
import type { JobView } from "@/lib/api";
import { useEditor } from "@/lib/editor-store";
import { PanelSection } from "../panel";

const KEYS: (keyof Adjustment)[] = ["exposure", "contrast", "saturation", "temperature", "vignette", "grain"];
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

/** Colour look preset + the six grade sliders, all within shared/limits.json. */
export function AdjustDrawer({ job }: { job: JobView | null }) {
  const project = useEditor((s) => s.project);
  const apply = useEditor((s) => s.apply);
  if (!project) return null;
  const looks = Object.entries(job?.looks ?? {}) as [LookId, Adjustment][];
  return (
    <div className="flex flex-col gap-5">
      {looks.length > 0 && (
        <PanelSection title="Look">
          <div className="flex flex-wrap gap-1.5">
            {looks.map(([id, adj]) => (
              <Pill key={id} active={project.look === id} onClick={() => apply((p) => setLook(p, id, adj))}>
                {cap(id)}
              </Pill>
            ))}
          </div>
        </PanelSection>
      )}
      <PanelSection title="Adjust">
        {KEYS.map((k) => (
          <Slider key={k} label={cap(k)} value={project.adjustment[k]} min={LIMITS.adjustment[k][0]}
                  max={LIMITS.adjustment[k][1]} step={0.01} onChange={(v) => apply((p) => setAdjustment(p, k, v))}
                  format={(v) => (v > 0 ? `+${v.toFixed(2)}` : v.toFixed(2))} showValue />
        ))}
      </PanelSection>
    </div>
  );
}
