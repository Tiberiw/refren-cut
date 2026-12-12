"use client";

import { fixWord } from "@composition/edits";
import { useEditor } from "@/lib/editor-store";
import { PanelSection } from "../panel";

const INPUT = "h-8 rounded-md border border-subtle bg-void px-2 text-xs text-primary outline-none focus:border-purple";

/** Selected caption line: fix each word's text and timing (kept between its neighbours). */
export function CaptionInspector() {
  const line = useEditor((s) => (s.selection.kind === "caption"
    ? s.project?.captions.find((l) => l.id === s.selection.id) ?? null : null));
  const apply = useEditor((s) => s.apply);
  if (!line) return null;
  return (
    <PanelSection title="Words">
      {line.words.map((w, i) => (
        <div key={i} className="grid grid-cols-[1fr_64px_64px] gap-1.5">
          <input aria-label={`Word ${i + 1} text`} value={w.w} className={INPUT}
                 onChange={(e) => apply((p) => fixWord(p, line.id, i, { w: e.target.value }))} />
          <input aria-label={`Word ${i + 1} start`} type="number" step={0.01} value={w.start} className={`${INPUT} tabular`}
                 onChange={(e) => e.target.value !== "" && apply((p) => fixWord(p, line.id, i, { start: Number(e.target.value) }))} />
          <input aria-label={`Word ${i + 1} end`} type="number" step={0.01} value={w.end} className={`${INPUT} tabular`}
                 onChange={(e) => e.target.value !== "" && apply((p) => fixWord(p, line.id, i, { end: Number(e.target.value) }))} />
        </div>
      ))}
      <p className="text-xs text-muted">Keep the lyrics exactly as sung (ă â î ș ț).</p>
    </PanelSection>
  );
}
