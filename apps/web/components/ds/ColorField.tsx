"use client";

import * as Popover from "@radix-ui/react-popover";

const HEX = /^#[0-9a-fA-F]{6}$/;

type Props = { label: string; value: string; onChange: (hex: string) => void };

/** Swatch button that opens a popover with a colour picker and a hex field. Emits upper-case #RRGGBB. */
export function ColorField({ label, value, onChange }: Props) {
  const emit = (v: string) => {
    if (HEX.test(v)) onChange(v.toUpperCase());
  };
  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <button
          type="button"
          aria-label={`${label} ${value}`}
          className="flex h-8 items-center gap-2 rounded-lg bg-control px-2 text-xs text-primary"
        >
          <span className="h-4 w-4 rounded border border-subtle" style={{ background: value }} />
          <span className="text-muted">{label}</span>
          <span className="tabular">{value}</span>
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          sideOffset={6}
          className="z-50 flex w-52 flex-col gap-2 rounded-xl border border-subtle bg-surface p-3 shadow-xl"
        >
          <input
            type="color"
            aria-label="Picker"
            value={value.toLowerCase()}
            onChange={(e) => emit(e.target.value)}
            className="h-28 w-full cursor-pointer rounded-lg border-0 bg-transparent"
          />
          <label className="flex items-center gap-2 text-xs text-muted">
            Hex
            <input
              aria-label="Hex"
              defaultValue={value}
              onChange={(e) => emit(e.target.value.trim())}
              className="h-8 flex-1 rounded-lg border border-subtle bg-void px-2 text-primary tabular outline-none focus:border-purple"
            />
          </label>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
