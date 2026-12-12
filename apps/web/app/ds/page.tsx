"use client";

import { useState } from "react";
import { Card } from "@/components/ds/Card";
import { ColorField } from "@/components/ds/ColorField";
import { CtaButton } from "@/components/ds/CtaButton";
import { DropZone } from "@/components/ds/DropZone";
import { AppMark, Header } from "@/components/ds/Header";
import { Pill } from "@/components/ds/Pill";
import { Slider } from "@/components/ds/Slider";
import { Toggle } from "@/components/ds/Toggle";

const SWATCHES = ["void", "panel", "surface", "control", "subtle", "primary", "muted", "purple", "blue", "yellow"];

/** Design-system gallery: every component in every state, to compare with the design system doc. */
export default function DesignSystemPage() {
  const [on, setOn] = useState(true);
  const [speed, setSpeed] = useState(1.8);
  const [preset, setPreset] = useState("Hero");
  const [color, setColor] = useState("#FFE500");
  return (
    <div className="flex min-h-screen flex-col">
      <Header left={<AppMark />} center={<span className="text-muted">Design system</span>}
              right={<CtaButton>Export</CtaButton>} />
      <main className="grid gap-8 p-8 md:grid-cols-2">
        <section className="flex flex-col gap-3">
          <h2 className="text-xs uppercase tracking-wider text-muted">Tokens</h2>
          <div className="grid grid-cols-5 gap-2">
            {SWATCHES.map((s) => (
              <div key={s} className="flex flex-col gap-1 text-[11px] text-muted">
                <div className="h-10 rounded-lg border border-subtle" style={{ background: `var(--color-${s})` }} />
                {s}
              </div>
            ))}
            <div className="flex flex-col gap-1 text-[11px] text-muted">
              <div className="h-10 rounded-lg bg-grad-export" />
              grad-export
            </div>
          </div>
        </section>
        <section className="flex flex-col gap-3">
          <h2 className="text-xs uppercase tracking-wider text-muted">Buttons and pills</h2>
          <div className="flex flex-wrap items-center gap-2">
            <CtaButton>Generate</CtaButton>
            <CtaButton disabled>Generate</CtaButton>
            {["Normal", "Montage", "Hero", "Bullet"].map((p) => (
              <Pill key={p} active={preset === p} onClick={() => setPreset(p)}>{p}</Pill>
            ))}
          </div>
          <div className="flex gap-4">
            <Toggle on={on} onChange={setOn} label="Frame blend" showLabel />
            <Toggle on={false} onChange={() => {}} label="Off" showLabel />
          </div>
        </section>
        <section className="flex flex-col gap-4 rounded-xl bg-panel p-4">
          <Slider label="Speed" value={speed} min={0.5} max={2} step={0.05} onChange={setSpeed}
                  format={(v) => `+${Math.round((v - 1) * 100)}%`} showValue />
          <ColorField label="Highlight" value={color} onChange={setColor} />
        </section>
        <section className="flex flex-col gap-3">
          <DropZone accept=".mp4,.mov" multiple onFiles={() => {}} label="Drop footage" hint=".mp4 or .mov, one or many" />
          <div className="flex gap-3">
            <Card className="h-32 w-20" />
            <Card selected className="h-32 w-20" />
          </div>
        </section>
      </main>
    </div>
  );
}
