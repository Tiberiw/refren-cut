import type { JobView } from "@/lib/api";
import { cn } from "@/lib/cn";

/** Header step indicator: done = primary text + purple dot, active = pulsing purple dot, pending = muted. */
export function StepBar({ steps }: { steps: JobView["steps"] }) {
  return (
    <ol className="flex items-center gap-4 text-xs">
      {steps.map((s) => (
        <li key={s.key} className="flex items-center gap-1.5">
          <span
            className={cn(
              "h-2 w-2 rounded-full",
              s.state === "done" && "bg-purple",
              s.state === "active" && "animate-pulse bg-purple",
              (s.state === "pending" || s.state === "skipped") && "border border-subtle bg-control",
            )}
          />
          <span
            aria-current={s.state === "active" ? "step" : undefined}
            className={cn(
              s.state === "done" || s.state === "active" ? "text-primary" : "text-muted",
              s.state === "skipped" && "line-through",
            )}
          >
            {s.label}
          </span>
        </li>
      ))}
    </ol>
  );
}
