"use client";

import { setFrameBlend, setSpeed } from "@composition/edits";
import { LIMITS } from "@composition/limits";
import { Slider } from "@/components/ds/Slider";
import { Toggle } from "@/components/ds/Toggle";
import { useEditor } from "@/lib/editor-store";
import { Hint, PanelSection, useSelectedShot } from "../panel";

/** Speed of the selected shot (0.5×–2×) and frame blending. */
export function SpeedDrawer() {
  const shot = useSelectedShot();
  const apply = useEditor((s) => s.apply);
  if (!shot) return <PanelSection title="Speed"><Hint>Select a shot on the timeline to change its speed.</Hint></PanelSection>;
  return (
    <PanelSection title="Speed">
      <Slider label="Speed" value={shot.speed} min={LIMITS.speed[0]} max={LIMITS.speed[1]} step={0.05}
              onChange={(v) => apply((p) => setSpeed(p, shot.id, v))} format={(v) => `${+v.toFixed(2)}×`} showValue />
      <Toggle on={shot.frame_blend} onChange={(on) => apply((p) => setFrameBlend(p, shot.id, on))}
              label="Frame blend" showLabel />
      <Hint>Don&apos;t change the speed of shots where the artist sings to camera: lip-sync breaks.</Hint>
    </PanelSection>
  );
}
