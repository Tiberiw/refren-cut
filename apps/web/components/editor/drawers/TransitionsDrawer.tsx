"use client";

import { setTransition } from "@composition/edits";
import type { Transition } from "@composition/types";
import { Pill } from "@/components/ds/Pill";
import { useEditor } from "@/lib/editor-store";
import { clock } from "@/lib/format";
import { Hint, PanelSection } from "../panel";

const OPTIONS: { id: Transition; label: string }[] = [
  { id: "none", label: "None" }, { id: "flash", label: "Flash" }, { id: "whip", label: "Whip" }, { id: "zoom", label: "Zoom" }, { id: "fade", label: "Fade" },
];

/** One row per cut (every shot after the first): the transition into that shot. */
export function TransitionsDrawer() {
  const project = useEditor((s) => s.project);
  const apply = useEditor((s) => s.apply);
  const select = useEditor((s) => s.select);
  if (!project) return null;
  const cuts = project.shots.slice(1);
  return (
    <PanelSection title="Transitions">
      {!cuts.length && <Hint>This clip has a single shot.</Hint>}
      {cuts.map((s, i) => (
        <div key={s.id} data-testid={`cut-${s.id}`} className="flex flex-col gap-1.5 rounded-lg bg-surface p-2"
             onMouseEnter={() => select({ kind: "shot", id: s.id })}>
          <span className="tabular text-[11px] text-muted">Cut {i + 1} · {clock(s.clip_t)} · into {s.shot_ref}</span>
          <div className="flex flex-wrap gap-1">
            {OPTIONS.map((o) => (
              <Pill key={o.id} active={s.transition_in === o.id} onClick={() => apply((p) => setTransition(p, s.id, o.id))}>
                {o.label}
              </Pill>
            ))}
          </div>
        </div>
      ))}
    </PanelSection>
  );
}
