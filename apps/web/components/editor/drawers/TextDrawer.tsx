"use client";

import { setCaptionStyle } from "@composition/edits";
import { useEffect, useState } from "react";
import { ColorField } from "@/components/ds/ColorField";
import { Pill } from "@/components/ds/Pill";
import { Toggle } from "@/components/ds/Toggle";
import { type FontEntry, getFonts } from "@/lib/api";
import { PRESETS, presetOf } from "@/lib/captionPresets";
import { useEditor } from "@/lib/editor-store";
import { useFontFaces } from "@/lib/useFontFaces";
import { PanelSection } from "../panel";

/** Caption font from the pool, colour presets + pickers, safe-zone overlay. Per clip. */
export function TextDrawer() {
  const project = useEditor((s) => s.project);
  const apply = useEditor((s) => s.apply);
  const safeZone = useEditor((s) => s.safeZone);
  const setSafeZone = useEditor((s) => s.setSafeZone);
  const [fonts, setFonts] = useState<FontEntry[]>([]);
  useEffect(() => {
    getFonts().then(setFonts).catch(() => setFonts([]));
  }, []);
  useFontFaces(fonts);
  if (!project) return null;
  const style = project.caption_style;
  const set = (change: Partial<typeof style>) => apply((p) => setCaptionStyle(p, { ...p.caption_style, ...change }));
  const active = presetOf(style);

  return (
    <div className="flex flex-col gap-5">
      <PanelSection title="Font">
        <select aria-label="Font" value={style.font} onChange={(e) => set({ font: e.target.value })}
                className="h-9 rounded-lg border border-subtle bg-control px-2 text-sm text-primary outline-none focus:border-purple"
                style={{ fontFamily: `"${style.font}"` }}>
          {fonts.map((f) => <option key={f.family} value={f.family} style={{ fontFamily: `"${f.family}"` }}>{f.family}</option>)}
          {!fonts.some((f) => f.family === style.font) && <option value={style.font}>{style.font}</option>}
        </select>
      </PanelSection>
      <PanelSection title="Colours">
        <div className="flex flex-wrap gap-1.5">
          {PRESETS.map((p) => (
            <Pill key={p.name} active={active === p.name}
                  onClick={() => set({ highlight: p.highlight, text: p.text, outline: p.outline })}>
              <span className="h-3 w-3 rounded-full border border-subtle" style={{ background: p.highlight }} />
              {p.name}
            </Pill>
          ))}
        </div>
        <div className="flex flex-col gap-2">
          <ColorField label="Highlight" value={style.highlight} onChange={(highlight) => set({ highlight })} />
          <ColorField label="Text" value={style.text} onChange={(text) => set({ text })} />
          <ColorField label="Outline" value={style.outline} onChange={(outline) => set({ outline })} />
        </div>
      </PanelSection>
      <PanelSection title="Guides">
        <Toggle on={safeZone} onChange={setSafeZone} label="Safe zone" showLabel />
      </PanelSection>
    </div>
  );
}
