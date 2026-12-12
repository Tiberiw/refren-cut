import type { ReactNode } from "react";

/** 48px top bar on surface with a hairline bottom border: left / centre / right slots. */
export function Header({ left, center, right }: { left?: ReactNode; center?: ReactNode; right?: ReactNode }) {
  return (
    <header className="grid h-12 shrink-0 grid-cols-[1fr_auto_1fr] items-center border-b border-subtle bg-surface px-4">
      <div className="flex items-center gap-3">{left}</div>
      <div className="flex items-center gap-3 text-sm">{center}</div>
      <div className="flex items-center justify-end gap-3">{right}</div>
    </header>
  );
}

/** App mark used in every header. */
export function AppMark() {
  return (
    <a href="/" className="flex items-center gap-2 text-sm font-semibold text-primary">
      <span className="grid h-6 w-6 place-items-center rounded-md bg-grad-export text-xs">R</span>
      Refrencut
    </a>
  );
}
