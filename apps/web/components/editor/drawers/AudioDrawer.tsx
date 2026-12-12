"use client";

import { setFade } from "@composition/edits";
import { LIMITS } from "@composition/limits";
import { useState } from "react";
import { Slider } from "@/components/ds/Slider";
import { Toggle } from "@/components/ds/Toggle";
import type { JobView } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useEditor } from "@/lib/editor-store";
import { clock, PART_LABEL } from "@/lib/format";
import { Hint, PanelSection, SMALL_BTN } from "../panel";

const DEFAULT_FADE = { in: 0.5, out: 0.8 };

/** Move moment (other candidate starts, with their lyric line), Length (server rebuild), fade toggles. */
export function AudioDrawer({ job }: { job: JobView | null }) {
  const project = useEditor((s) => s.project);
  const apply = useEditor((s) => s.apply);
  const runAction = useEditor((s) => s.runAction);
  const busy = useEditor((s) => s.busy);
  const [length, setLength] = useState<number | null>(null);
  if (!project) return null;
  const range = project.meta.ai_pick ? LIMITS.ai_length : LIMITS.user_length;
  const shown = length ?? Math.round(project.length);
  const moments = job?.moments ?? [];

  return (
    <div className="flex flex-col gap-5">
      <PanelSection title="Moment">
        {!moments.length && <Hint>No other moments found for this song.</Hint>}
        <div className="flex flex-col gap-1">
          {moments.map((m) => {
            const current = Math.abs(m.start - project.song_start) < 0.05;
            return (
              <button key={m.start} type="button" disabled={busy || current}
                      onClick={() => void runAction("move_moment", m.start)}
                      className={cn("flex flex-col rounded-lg border px-2.5 py-1.5 text-left",
                                    current ? "border-purple bg-surface" : "border-transparent bg-control hover:border-subtle")}>
                <span className="tabular text-[11px] text-muted">{clock(m.start)} · {PART_LABEL[m.part]}</span>
                <span className="truncate text-xs text-primary">„{m.lyric}”</span>
              </button>
            );
          })}
        </div>
      </PanelSection>
      <PanelSection title="Length">
        <Slider label="Length" value={shown} min={range[0]} max={range[1]} step={1} onChange={setLength}
                format={(v) => `${v}s`} showValue />
        <button type="button" className={SMALL_BTN} disabled={busy || length === null || length === Math.round(project.length)}
                onClick={async () => {
                  await runAction("set_length", shown);
                  setLength(null);
                }}>
          Apply length
        </button>
        <Hint>The end snaps to a downbeat; cuts and captions are rebuilt.</Hint>
      </PanelSection>
      <PanelSection title="Fades">
        <div className="flex gap-6">
          <Toggle on={project.audio.fade_in > 0} label="Fade in" showLabel
                  onChange={(on) => apply((p) => setFade(p, "in", on ? DEFAULT_FADE.in : 0))} />
          <Toggle on={project.audio.fade_out > 0} label="Fade out" showLabel
                  onChange={(on) => apply((p) => setFade(p, "out", on ? DEFAULT_FADE.out : 0))} />
        </div>
      </PanelSection>
    </div>
  );
}
