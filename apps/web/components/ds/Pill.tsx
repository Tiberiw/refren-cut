"use client";

import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { active?: boolean };

/** Preset / tool pill. Inactive: control fill + muted text. Active: surface fill + 1.5px purple border. */
export function Pill({ active = false, className, children, ...rest }: Props) {
  return (
    <button
      type="button"
      aria-pressed={active}
      className={cn(
        "inline-flex h-8 items-center gap-1.5 rounded-full px-3.5 text-xs font-medium transition",
        active
          ? "border-[1.5px] border-purple bg-surface text-primary"
          : "border-[1.5px] border-transparent bg-control text-muted hover:text-primary",
        className,
      )}
      {...rest}
    >
      {children}
    </button>
  );
}
