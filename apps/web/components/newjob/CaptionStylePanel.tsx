"use client";

import type { CaptionStyle } from "@composition/types";
import { ColorField } from "@/components/ds/ColorField";
import { Pill } from "@/components/ds/Pill";
import type { FontEntry } from "@/lib/api";
import { PRESETS, presetOf } from "@/lib/captionPresets";
import { CaptionPreview } from "./CaptionPreview";

type Props = { value: CaptionStyle; onChange: (s: CaptionStyle) => void; fonts: FontEntry[]; background?: string };

/** Font from the pool, colour presets + pickers, and the live 9:16 preview. */
export function CaptionStylePanel({ value, onChange, fonts, background }: Props) {
  const active = presetOf(value);
  const size = fonts.find((f) => f.family === value.font)?.size ?? 88;
  return (
    <div className="flex gap-5">
      <CaptionPreview style={value} size={size} background={background} />
      <div className="flex min-w-0 flex-1 flex-col gap-4">
        <label className="flex flex-col gap-1.5 text-xs text-muted">
          Font
          <select
            aria-label="Font"
            value={value.font}
            onChange={(e) => onChange({ ...value, font: e.target.value })}
            className="h-9 rounded-lg border border-subtle bg-control px-2 text-sm text-primary outline-none focus:border-purple"
            style={{ fontFamily: `"${value.font}"` }}
          >
            {fonts.map((f) => (
              <option key={f.family} value={f.family} style={{ fontFamily: `"${f.family}"` }}>
                {f.family}
              </option>
            ))}
          </select>
        </label>
        <div className="flex flex-col gap-1.5">
          <span className="text-xs text-muted">Presets</span>
          <div className="flex flex-wrap gap-1.5">
            {PRESETS.map((p) => (
              <Pill
                key={p.name}
                active={active === p.name}
                onClick={() => onChange({ ...value, highlight: p.highlight, text: p.text, outline: p.outline })}
              >
                <span className="h-3 w-3 rounded-full border border-subtle" style={{ background: p.highlight }} />
                {p.name}
              </Pill>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <ColorField label="Highlight" value={value.highlight} onChange={(highlight) => onChange({ ...value, highlight })} />
          <ColorField label="Text" value={value.text} onChange={(text) => onChange({ ...value, text })} />
          <ColorField label="Outline" value={value.outline} onChange={(outline) => onChange({ ...value, outline })} />
        </div>
      </div>
    </div>
  );
}
