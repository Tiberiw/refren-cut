"use client";

import { moveCrop, nudgeCut, setFrameBlend, setPunch, setSpeed, slip } from "@composition/edits";
import { LIMITS } from "@composition/limits";
import { Slider } from "@/components/ds/Slider";
import { Toggle } from "@/components/ds/Toggle";
import { useEditor } from "@/lib/editor-store";
import { Hint, PanelSection, SMALL_BTN, useSelectedShot } from "../panel";

/** Selected shot: crop, speed + frame blend, slip, cut nudges (±1 beat), punch-in. */
export function ShotInspector() {
  const shot = useSelectedShot();
  const index = useEditor((s) => s.project?.shots.findIndex((x) => x.id === shot?.id) ?? -1);
  const count = useEditor((s) => s.project?.shots.length ?? 0);
  const snap = useEditor((s) => s.snap);
  const apply = useEditor((s) => s.apply);
  if (!shot) return null;
  const pct = (v: number) => `${Math.round(v * 100)}%`;

  return (
    <div className="flex flex-col gap-5">
      <PanelSection title="Crop">
        <Slider label="Crop X" value={shot.crop_x} min={0} max={1} step={0.01} format={pct} showValue
                onChange={(v) => apply((p) => moveCrop(p, shot.id, v, shot.crop_y))} />
        <Slider label="Crop Y" value={shot.crop_y} min={0} max={1} step={0.01} format={pct} showValue
                onChange={(v) => apply((p) => moveCrop(p, shot.id, shot.crop_x, v))} />
      </PanelSection>
      <PanelSection title="Speed">
        <Slider label="Shot speed" value={shot.speed} min={LIMITS.speed[0]} max={LIMITS.speed[1]} step={0.05}
                format={(v) => `${+v.toFixed(2)}×`} showValue onChange={(v) => apply((p) => setSpeed(p, shot.id, v))} />
        <Toggle on={shot.frame_blend} onChange={(on) => apply((p) => setFrameBlend(p, shot.id, on))}
                label="Frame blend" showLabel />
      </PanelSection>
      <PanelSection title="Slip">
        <div className="flex items-center gap-2">
          <button type="button" className={SMALL_BTN} onClick={() => apply((p) => slip(p, shot.id, -0.5))}>−0.5s</button>
          <button type="button" className={SMALL_BTN} onClick={() => apply((p) => slip(p, shot.id, -0.1))}>−0.1s</button>
          <span className="tabular flex-1 text-center text-xs text-primary">{shot.footage_start.toFixed(2)}s</span>
          <button type="button" className={SMALL_BTN} onClick={() => apply((p) => slip(p, shot.id, 0.1))}>+0.1s</button>
          <button type="button" className={SMALL_BTN} onClick={() => apply((p) => slip(p, shot.id, 0.5))}>+0.5s</button>
        </div>
      </PanelSection>
      <PanelSection title="Cuts">
        <div className="grid grid-cols-2 gap-2">
          <button type="button" className={SMALL_BTN} disabled={index <= 0}
                  onClick={() => apply((p) => nudgeCut(p, index - 1, -1, snap))}>Cut before −1 beat</button>
          <button type="button" className={SMALL_BTN} disabled={index <= 0}
                  onClick={() => apply((p) => nudgeCut(p, index - 1, 1, snap))}>Cut before +1 beat</button>
          <button type="button" className={SMALL_BTN} disabled={index >= count - 1}
                  onClick={() => apply((p) => nudgeCut(p, index, -1, snap))}>Cut after −1 beat</button>
          <button type="button" className={SMALL_BTN} disabled={index >= count - 1}
                  onClick={() => apply((p) => nudgeCut(p, index, 1, snap))}>Cut after +1 beat</button>
        </div>
      </PanelSection>
      <PanelSection title="Punch-in">
        <Slider label="Punch-in" value={shot.punch} min={LIMITS.punch[0]} max={LIMITS.punch[1]} step={0.01}
                format={(v) => `${Math.round(v * 100)}%`} showValue disabled={shot.transition_in !== "none"}
                onChange={(v) => apply((p) => setPunch(p, shot.id, v))} />
        {shot.transition_in !== "none" && (
          <Hint>The {shot.transition_in} transition replaces the punch-in on this cut (one hit per cut).
            Set the transition to None to use a punch-in.</Hint>
        )}
      </PanelSection>
    </div>
  );
}
