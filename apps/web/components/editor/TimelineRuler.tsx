"use client";

import { clock } from "@/lib/format";

/** Time ruler: a tick every second, a label every `labelEvery` seconds. Click/drag to scrub. */
export function TimelineRuler({ length, pxPerSec, onScrub }: {
  length: number; pxPerSec: number; onScrub: (t: number) => void;
}) {
  const labelEvery = pxPerSec >= 60 ? 1 : pxPerSec >= 25 ? 2 : 5;
  const ticks = Array.from({ length: Math.floor(length) + 1 }, (_, i) => i);
  const scrub = (e: React.PointerEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    onScrub(Math.min(length, Math.max(0, (e.clientX - r.left) / pxPerSec)));
  };
  return (
    <div
      className="relative h-6 cursor-pointer select-none border-b border-subtle"
      style={{ width: length * pxPerSec }}
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        scrub(e);
      }}
      onPointerMove={(e) => e.buttons === 1 && scrub(e)}
    >
      {ticks.map((s) => (
        <div key={s} className="absolute bottom-0" style={{ left: s * pxPerSec }}>
          <div className={`w-px bg-subtle ${s % labelEvery === 0 ? "h-2.5" : "h-1.5"}`} />
          {s % labelEvery === 0 && (
            <span className="tabular absolute bottom-3 left-1 text-[10px] text-muted">{clock(s)}</span>
          )}
        </div>
      ))}
    </div>
  );
}
