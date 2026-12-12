"use client";

import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

/** The one primary action of a screen (Generate, Export): purple→blue gradient, white text, never yellow. */
export function CtaButton({ disabled, className, children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      disabled={disabled}
      className={cn(
        "inline-flex h-9 items-center gap-2 rounded-lg px-5 text-sm font-semibold transition",
        disabled ? "cursor-not-allowed bg-control text-muted" : "bg-grad-export text-primary hover:brightness-110",
        className,
      )}
      {...rest}
    >
      {children}
    </button>
  );
}
