"use client";

import { setVisual } from "@composition/edits";
import type { VisualStyle } from "@composition/types";
import { STYLES } from "@composition/visualizer/styles";
import { Pill } from "@/components/ds/Pill";
import { Slider } from "@/components/ds/Slider";
import { useEditor } from "@/lib/editor-store";
import { PanelSection } from "../panel";

/** Music visualizer: the style (every preset in styles.ts; one without a reference shows as pending),
 *  where the lyric symbol sits, and the raindrops. Changes preview instantly; Save re-renders. */
export function VisualDrawer() {
  const project = useEditor((s) => s.project);
  const apply = useEditor((s) => s.apply);
  const visual = project?.visual;
  if (!project || !visual) return null;
  const styles = Object.values(STYLES);
  const layers = STYLES[visual.style].layers;
  // how the chosen style uses the symbol: placed freely, or built into the style
  const builtIn = layers.object === "case" && layers.symbol === "artwork" ? "In this style the symbol is the CD's artwork."
    : layers.backdrop ? "In this style the symbol is the black-and-white backdrop."
    : layers.symbol === "off" ? "This style doesn't show the symbol."
    : null;
  return (
    <div className="flex flex-col gap-5">
      <PanelSection title="Style">
        <div className="flex flex-col gap-1.5">
          {styles.map((st) => (
            <Pill key={st.id} active={visual.style === st.id} disabled={!st.ready}
                  className="h-auto justify-start whitespace-normal py-2 text-left disabled:cursor-not-allowed disabled:opacity-60"
                  onClick={() => apply((p) => setVisual(p, { style: st.id as VisualStyle }))}>
              {st.id} · {st.ready ? st.name : "Reference pending"}
            </Pill>
          ))}
        </div>
      </PanelSection>
      {visual.mode !== "visualizer" ? (
        <p className="text-xs text-muted">Over footage the style sets the lyrics&apos; typography.</p>
      ) : (<>
      <PanelSection title="Symbol">
        {visual.symbol && builtIn ? (
          <p className="text-xs text-muted">{builtIn}</p>
        ) : visual.symbol ? (
          <div className="flex gap-1.5">
            {(["beside", "behind"] as const).map((pl) => (
              <Pill key={pl} active={(visual.placement ?? "behind") === pl}
                    onClick={() => apply((p) => setVisual(p, { placement: pl }))}>
                {pl === "beside" ? "Beside" : "Behind"}
              </Pill>
            ))}
          </div>
        ) : (
          <p className="text-xs text-muted">No symbol for this song.</p>
        )}
      </PanelSection>
      <PanelSection title="Rain">
        <Slider label="Raindrops" value={visual.rain} min={0} max={1} step={0.05}
                onChange={(v) => apply((p) => setVisual(p, { rain: v }))} format={(v) => `${Math.round(v * 100)}%`} showValue />
      </PanelSection>
      </>)}
    </div>
  );
}
