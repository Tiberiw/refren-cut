"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Pill } from "@/components/ds/Pill";
import { type ChatBody, type ChatClipResult, type ChatTurn, type JobView, restoreVersion, sendChat } from "@/lib/api";
import { orderClips } from "./ResultsGrid";

type Props = {
  job: JobView;
  pausedAt: Record<string, number | null>; // clip id → where its video is paused
  onChanged?: () => void; // a clip changed: refresh the job now instead of at the next poll
};

type Message = ChatTurn & { results?: ChatClipResult[]; error?: boolean };

function fmtT(t: number): string {
  const s = Math.floor(t * 10) / 10;
  return `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;
}

/** Clip id → how the user sees it: "#1" by rank, variants "#1 v1". */
function useLabels(job: JobView): { id: string; label: string }[] {
  return useMemo(() => orderClips(job).map(({ clip, rank, originalRank }, i) => {
    if (clip.variant_of) return { id: clip.clip_id, label: `#${originalRank ?? "?"} v${clip.clip_id.split("-v").pop()}` };
    return { id: clip.clip_id, label: `#${rank ?? i + 1}` };
  }), [job]);
}

function Result({ r, label, jobId, onChanged }: { r: ChatClipResult; label: string; jobId: string; onChanged?: () => void }) {
  const [undone, setUndone] = useState(false);
  const canUndo = r.version !== null && r.previous_version !== null;
  async function undo() {
    if (undone || !canUndo) return;
    setUndone(true);
    await restoreVersion(jobId, r.clip_id, r.previous_version!);
    onChanged?.();
  }
  return (
    <div className="flex flex-col gap-1">
      {r.applied.length > 0 && (
        <div className="flex items-center gap-2">
          <span className="rounded-md bg-control px-2 py-1 text-[11px] text-muted">
            {label} · {r.applied.join(" · ")}
          </span>
          {canUndo && (
            <button type="button" aria-label={`Undo ${label}`} disabled={undone} onClick={undo}
                    className="text-[11px] text-muted hover:text-primary disabled:opacity-50">
              {undone ? "Undone" : "Undo"}
            </button>
          )}
        </div>
      )}
      {r.failed.map((f) => (
        <span key={f} className="text-[11px] text-muted">{label} · couldn&apos;t: {f}</span>
      ))}
    </div>
  );
}

/** Results-screen chat: ask for clip changes in plain words; the AI applies them as new, undoable versions. */
export function ChatPanel({ job, pausedAt, onChanged }: Props) {
  const labels = useLabels(job);
  const labelOf = (id: string) => labels.find((l) => l.id === id)?.label ?? id;
  const [target, setTarget] = useState("all");
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [dismissed, setDismissed] = useState<number | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const paused = target !== "all" ? pausedAt[target] ?? null : null;
  const at = paused !== null && paused !== dismissed ? paused : null;

  useEffect(() => {
    // Braces matter: newer Chrome returns a Promise here, and an effect may only return a cleanup.
    bottom.current?.scrollIntoView?.({ block: "end" });
  }, [messages, waiting]);

  async function send() {
    const message = text.trim();
    if (!message || waiting) return;
    const history: ChatTurn[] = messages.filter((m) => !m.error).map(({ role, text }) => ({ role, text }));
    const body: ChatBody = { message, target, history };
    if (at !== null) body.at = at;
    setMessages((ms) => [...ms, { role: "user", text: message }]);
    setText("");
    setWaiting(true);
    try {
      const res = await sendChat(job.id, body);
      setMessages((ms) => [...ms, { role: "ai", text: res.reply, results: res.results }]);
      if (res.results.some((r) => r.applied.length)) onChanged?.();
    } catch (e) {
      setMessages((ms) => [...ms, { role: "ai", text: e instanceof Error ? e.message : "Something went wrong.", error: true }]);
    } finally {
      setWaiting(false);
    }
  }

  return (
    <aside className="flex h-full w-[360px] shrink-0 flex-col border-l border-subtle bg-panel">
      <div className="flex flex-col gap-3 border-b border-subtle p-4">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">Chat</h2>
        <div className="flex flex-wrap gap-2">
          <Pill active={target === "all"} onClick={() => setTarget("all")} aria-label="All clips">All</Pill>
          {labels.map((l) => (
            <Pill key={l.id} active={target === l.id} onClick={() => setTarget(l.id)}>{l.label}</Pill>
          ))}
        </div>
      </div>
      <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
        {messages.length === 0 && (
          <p className="text-xs leading-relaxed text-muted">
            Ask for a change in your own words: &ldquo;make #2 calmer&rdquo;, &ldquo;no flashes&rdquo;, &ldquo;start
            #1 on the last chorus&rdquo;, &ldquo;swap the shot at 0:05 for a crowd shot&rdquo;. Pause a clip to point
            at a moment.
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className="flex flex-col gap-2">
            <p className={m.role === "user"
              ? "self-end rounded-xl bg-surface px-3 py-2 text-sm text-primary"
              : "text-sm leading-snug text-primary"}>
              {m.text}
            </p>
            {m.results?.map((r) => (
              <Result key={r.clip_id} r={r} label={labelOf(r.clip_id)} jobId={job.id} onChanged={onChanged} />
            ))}
          </div>
        ))}
        {waiting && <p className="text-xs text-muted">Thinking…</p>}
        <div ref={bottom} />
      </div>
      <div className="flex flex-col gap-2 border-t border-subtle p-4">
        {at !== null && (
          <span className="inline-flex w-fit items-center gap-1 rounded-md bg-control px-2 py-1 text-[11px] text-muted">
            at {fmtT(at)}
            <button type="button" aria-label="Remove time" onClick={() => setDismissed(at)}
                    className="text-muted hover:text-primary">×</button>
          </span>
        )}
        <div className="flex items-end gap-2">
          <textarea
            aria-label="Ask for a change"
            rows={2}
            value={text}
            disabled={waiting}
            placeholder={target === "all" ? "Ask for a change to all clips…" : `Ask for a change to ${labelOf(target)}…`}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
            className="min-w-0 flex-1 resize-none rounded-lg border border-subtle bg-control px-3 py-2 text-sm text-primary placeholder:text-muted focus:outline-none disabled:opacity-60"
          />
          <button type="button" aria-label="Send" disabled={waiting || !text.trim()} onClick={() => void send()}
                  className="h-9 rounded-lg bg-control px-3 text-xs text-primary hover:bg-subtle disabled:text-muted">
            Send
          </button>
        </div>
      </div>
    </aside>
  );
}
