"use client";

import { useEffect, useState } from "react";
import { Pill } from "@/components/ds/Pill";
import { Toggle } from "@/components/ds/Toggle";
import { ApiError, type BenchmarkView, getBenchmark, startBenchmark } from "@/lib/api";

/** Romanian pop, Romania: the genre + country the demo benchmarks against. */
export const DEFAULT_BENCHMARK_QUERY = "#muzicaromaneasca #popromanesc #muzicanoua";

const running = (v: BenchmarkView | null) => !!v && (v.status === "scanning" || v.status === "watching");

function statusLine(v: BenchmarkView | null, error: string | null): string {
  if (error) return `Can't start the scan: ${error}. Jobs still run without it.`;
  if (!v) return "Starting…";
  if (v.status === "failed") return `Scan failed: ${v.message}. Jobs still run without it.`;
  if (v.status === "done" && v.brief) return `Benchmarked against ${v.brief.n_videos} TikToks`;
  return `${v.message}…`;
}

/** "Benchmark against TikTok": starts a scan as soon as it is ticked, polls it, reports the scan id. */
export function BenchmarkPanel({ onChange }: { onChange: (scanId: string | null) => void }) {
  const [on, setOn] = useState(false);
  const [query, setQuery] = useState(DEFAULT_BENCHMARK_QUERY);
  const [view, setView] = useState<BenchmarkView | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function scan(force: boolean) {
    setError(null);
    try {
      const v = await startBenchmark(query, force);
      setView(v);
      onChange(v.id);
    } catch (e) {
      setView(null);
      onChange(null);
      setError(e instanceof ApiError ? e.message : "the API is not answering");
    }
  }

  function toggle(next: boolean) {
    setOn(next);
    if (next) void scan(false);
    else {
      setView(null);
      setError(null);
      onChange(null);
    }
  }

  useEffect(() => {
    if (!on || !view || !running(view)) return;
    const t = setInterval(() => {
      getBenchmark(view.id).then(setView).catch(() => {});
    }, 2000);
    return () => clearInterval(t);
  }, [on, view]);

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-subtle bg-panel p-4">
      <Toggle on={on} onChange={toggle} label="Benchmark against TikTok" showLabel />
      <p className="text-xs text-muted">
        Watches this week&apos;s top TikToks for these sounds, @artists or #hashtags and plans the clips the way the
        winners are cut.
      </p>
      {on && (
        <>
          <div className="flex gap-2">
            <input
              aria-label="TikTok search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && void scan(true)}
              className="h-8 flex-1 rounded-lg border border-subtle bg-void px-3 text-xs text-primary outline-none focus:border-purple"
            />
            <Pill onClick={() => void scan(true)}>Scan now</Pill>
          </div>
          <p role="status" className="text-xs text-muted">
            {running(view) && <span className="mr-1.5 inline-block h-2 w-2 animate-pulse rounded-full bg-purple" />}
            {statusLine(view, error)}
          </p>
          {view?.status === "done" && view.brief && view.brief.rules.length > 0 && (
            <ul className="flex flex-col gap-1 text-xs">
              {view.brief.rules.slice(0, 3).map((r) => (
                <li key={r.text} className="text-primary">
                  {r.text} <span className="text-muted">· winners {r.winners}, others {r.others}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
