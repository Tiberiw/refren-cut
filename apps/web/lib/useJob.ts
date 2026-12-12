"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getJob, type JobView } from "./api";
import { fakeJobAt } from "./fake-job";

const POLL_MS = 2000;

/** Keep polling while the job runs, or while any clip is still rendering / updating (variants, saves). */
export function needsPolling(job: JobView | null): boolean {
  if (!job) return true;
  if (job.status === "failed") return false;
  if (job.status !== "done") return true;
  return job.clips.some((c) => c.status === "planned" || c.status === "rendering" || c.status === "updating");
}

export function useJob(id: string, fake: boolean) {
  const [job, setJob] = useState<JobView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const started = useRef(Date.now());
  const [tick, setTick] = useState(0);

  const refresh = useCallback(async () => {
    if (fake) {
      setJob(fakeJobAt(Date.now() - started.current));
      return;
    }
    try {
      setJob(await getJob(id));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Can't reach the API.");
    }
  }, [id, fake]);

  useEffect(() => {
    void refresh();
  }, [refresh, tick]);

  useEffect(() => {
    if (!needsPolling(job) && !error) return;
    const timer = setTimeout(() => setTick((n) => n + 1), fake ? 500 : POLL_MS);
    return () => clearTimeout(timer);
  }, [job, error, fake]);

  return { job, error, refresh };
}
