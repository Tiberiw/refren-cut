"use client";

import { STYLES } from "@composition/visualizer/styles";
import { Pill } from "@/components/ds/Pill";

type Placement = "auto" | "beside" | "behind";

/** No footage: which visualizer styles the 4 drafts take turns through (every preset in styles.ts; one
 *  without a reference is shown as pending), and where the lyric symbol goes. */
export function VisualizerPicker({ styles, onStyles, placement, onPlacement }: {
  styles: string[]; onStyles: (s: string[]) => void; placement: Placement; onPlacement: (p: Placement) => void;
}) {
  const toggle = (id: string) => {
    if (styles.includes(id)) {
      if (styles.length > 1) onStyles(styles.filter((s) => s !== id)); // never empty
    } else {
      const order = Object.keys(STYLES);
      onStyles([...styles, id].sort((a, b) => order.indexOf(a) - order.indexOf(b)));
    }
  };
  return (
    <div className="flex flex-col gap-3">
      <p className="text-xs text-muted">The 4 drafts take turns through the styles you pick.</p>
      <div role="group" aria-label="Visualizer styles" className="flex flex-wrap gap-1.5">
        {Object.values(STYLES).map((st) => (
          <Pill key={st.id} active={styles.includes(st.id)} disabled={!st.ready} title={st.name}
                className="disabled:cursor-not-allowed disabled:opacity-60" onClick={() => toggle(st.id)}>
            {st.id} · {st.ready ? st.name.split(" & ")[0] : "Reference pending"}
          </Pill>
        ))}
      </div>
      <div className="flex items-center gap-1.5">
        <span className="mr-1 text-xs text-muted">Symbol</span>
        {(["auto", "beside", "behind"] as const).map((p) => (
          <Pill key={p} active={placement === p} onClick={() => onPlacement(p)}>
            {p === "auto" ? "Auto" : p === "beside" ? "Beside" : "Behind"}
          </Pill>
        ))}
      </div>
    </div>
  );
}
