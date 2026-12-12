"use client";

import { useEffect, useRef } from "react";
import type { JobView } from "@/lib/api";
import { clock } from "@/lib/format";

/** Plain-English log; timestamps muted, newest line in primary, auto-scrolls to the bottom. */
export function LiveLog({ log }: { log: JobView["log"] }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Scroll only the log box, never the page.
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [log.length]);
  return (
    <div ref={box} className="flex h-full flex-col gap-1 overflow-y-auto text-sm">
      {log.map((l, i) => (
        <div key={i} className="flex gap-3">
          <span className="tabular w-10 shrink-0 text-muted">{clock(l.t)}</span>
          <span className={i === log.length - 1 ? "text-primary" : "text-muted"}>{l.msg}</span>
        </div>
      ))}
    </div>
  );
}
