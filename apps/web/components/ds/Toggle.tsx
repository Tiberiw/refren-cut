"use client";

import { cn } from "@/lib/cn";

type Props = { on: boolean; onChange: (on: boolean) => void; label: string; showLabel?: boolean };

/** Matte black pill track; the thumb moves right and turns neon yellow when on. */
export function Toggle({ on, onChange, label, showLabel = false }: Props) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-muted">
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-label={label}
        onClick={() => onChange(!on)}
        className="relative h-5 w-9 shrink-0 rounded-full border border-subtle bg-void transition"
      >
        <span
          data-testid="toggle-thumb"
          className={cn(
            "absolute top-1/2 h-3.5 w-3.5 -translate-y-1/2 rounded-full transition-all",
            on ? "left-[18px] bg-yellow" : "left-0.5 bg-thumb-off",
          )}
        />
      </button>
      {showLabel && <span className={on ? "text-primary" : undefined}>{label}</span>}
    </label>
  );
}
