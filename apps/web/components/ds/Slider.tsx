"use client";

import { useState } from "react";

type Props = {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
  format?: (value: number) => string;
  showValue?: boolean;
  disabled?: boolean;
};

/** 3px control track, blue fill to the thumb, 14px yellow thumb, yellow value badge while dragging.
 *  A transparent native range input sits on top for mouse, keyboard and accessibility. */
export function Slider({ label, value, min, max, step, onChange, format = String, showValue = false,
                         disabled = false }: Props) {
  const [dragging, setDragging] = useState(false);
  const pct = max > min ? ((value - min) / (max - min)) * 100 : 0;
  return (
    <div className={`flex flex-col gap-1.5 ${disabled ? "opacity-40" : ""}`}>
      <div className="flex items-center justify-between text-xs">
        <span className="text-muted">{label}</span>
        {showValue && <span className="tabular text-primary">{format(value)}</span>}
      </div>
      <div className="relative h-5">
        <div className="absolute inset-x-0 top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-control" />
        <div
          data-testid="slider-fill"
          className="absolute left-0 top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-blue"
          style={{ width: `${pct}%` }}
        />
        <div
          className="pointer-events-none absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-yellow"
          style={{ left: `${pct}%` }}
        />
        {dragging && (
          <div
            className="pointer-events-none absolute -top-7 -translate-x-1/2 rounded-full bg-yellow px-2 py-0.5 text-[11px] font-bold text-void tabular"
            style={{ left: `${pct}%` }}
          >
            {format(value)}
          </div>
        )}
        <input
          type="range"
          aria-label={label}
          min={min}
          max={max}
          step={step}
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(Number(e.target.value))}
          onPointerDown={() => setDragging(true)}
          onPointerUp={() => setDragging(false)}
          onPointerCancel={() => setDragging(false)}
          onBlur={() => setDragging(false)}
          className={`absolute inset-0 h-full w-full opacity-0 ${disabled ? "cursor-not-allowed" : "cursor-pointer"}`}
        />
      </div>
    </div>
  );
}
