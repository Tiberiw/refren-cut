import type { HTMLAttributes } from "react";
import { cn } from "@/lib/cn";

type Props = HTMLAttributes<HTMLDivElement> & { selected?: boolean };

/** Surface card. Selected: uniform 2px solid yellow frame. Unselected: 1px hairline. */
export function Card({ selected = false, className, children, ...rest }: Props) {
  return (
    <div
      data-testid="card"
      className={cn(
        "rounded-xl bg-surface transition",
        selected ? "border-2 border-yellow" : "border border-subtle",
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  );
}
