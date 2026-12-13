"use client";

import { useState } from "react";
import { AppMark, Header } from "@/components/ds/Header";
import type { JobView } from "@/lib/api";
import { LiveLog } from "./LiveLog";
import { LiveWaveform } from "./LiveWaveform";
import { ChatPanel } from "./ChatPanel";
import { ResultsGrid } from "./ResultsGrid";
import { ShotStrip } from "./ShotStrip";
import { StepBar } from "./StepBar";
import { TrendsPanel } from "./TrendsPanel";

type Props = {
  job: JobView;
  onEdit: (clipId: string) => void;
  onVariant: (clipId: string) => void;
  notice?: string | null;
  onChanged?: () => void; // the chat changed a clip: refresh now
};

function Panel({ title, children, className = "" }: { title: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`flex min-h-0 flex-col gap-3 rounded-xl border border-subtle bg-panel p-4 ${className}`}>
      <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">{title}</h2>
      {children}
    </section>
  );
}

/** Generating (live) while the job runs, Results once it is done. */
export function JobScreen({ job, onEdit, onVariant, notice, onChanged }: Props) {
  const [pausedAt, setPausedAt] = useState<Record<string, number | null>>({});
  const done = job.status === "done";
  const originals = job.clips.filter((c) => !c.variant_of).length;
  const brief = job.benchmark?.status === "done" ? job.benchmark.brief : null;
  return (
    <div className="flex min-h-screen flex-col">
      <Header
        left={<AppMark />}
        center={done ? <span className="text-muted">{originals} clips</span> : <StepBar steps={job.steps} />}
        right={<a href="/" className="text-xs text-muted hover:text-primary">New job</a>}
      />
      {job.status === "failed" && (
        <p role="alert" className="mx-8 mt-6 rounded-xl border border-subtle bg-panel p-4 text-sm text-primary">
          The job stopped: {job.error ?? "unknown error"}
        </p>
      )}
      {notice && <p role="status" className="mx-8 mt-4 text-sm text-muted">{notice}</p>}
      {done ? (
        <div className="flex flex-1">
          <main className="flex min-w-0 flex-1 flex-col gap-6 p-8">
            {brief && <TrendsPanel brief={brief} />}
            <ResultsGrid job={job} onEdit={onEdit} onVariant={onVariant}
                         onPausedAt={(id, t) => setPausedAt((p) => ({ ...p, [id]: t }))} />
          </main>
          <div className="sticky top-0 h-screen shrink-0">
            <ChatPanel job={job} pausedAt={pausedAt} onChanged={onChanged} />
          </div>
        </div>
      ) : (
        <main className="flex flex-1 flex-col gap-4 p-6">
          <LiveWaveform song={job.song} scanning={job.status === "analysing"} />
          {brief && <TrendsPanel brief={brief} />}
          <div className="grid min-h-0 gap-4 lg:grid-cols-[2fr_3fr]">
            <Panel title="Live log" className="max-h-[60vh]">
              <LiveLog log={job.log} />
            </Panel>
            <div className="flex min-h-0 flex-col gap-4">
              <Panel title="Clips">
                {job.clips.length ? (
                  <ResultsGrid job={job} onEdit={onEdit} onVariant={onVariant} compact />
                ) : (
                  <p className="text-xs text-muted">Clips appear here as each one finishes.</p>
                )}
              </Panel>
              <Panel title="Shots">
                {job.shots.length ? <ShotStrip shots={job.shots} /> : <p className="text-xs text-muted">Watching footage…</p>}
              </Panel>
            </div>
          </div>
        </main>
      )}
    </div>
  );
}
