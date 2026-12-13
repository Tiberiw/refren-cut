"use client";

import { useState } from "react";
import { Card } from "@/components/ds/Card";
import { type ClipView, downloadUrl } from "@/lib/api";
import { PART_LABEL } from "@/lib/format";
import { LivePreview } from "./LivePreview";

type Props = {
  jobId: string;
  clip: ClipView;
  rank: number | null; // shown once the job is sorted
  originalRank?: number | null; // for variants: rank of the clip it varies
  onEdit: (clipId: string) => void;
  onVariant: (clipId: string) => void;
  compact?: boolean;
  onPausedAt?: (clipId: string, t: number | null) => void; // the chat's "here" (null while playing)
};

const BTN = "h-8 rounded-lg bg-control px-3 text-xs text-primary transition hover:bg-subtle disabled:text-muted";

function Badge({ clip, rank, originalRank }: Pick<Props, "clip" | "rank" | "originalRank">) {
  if (clip.variant_of) {
    return <span className="text-xs text-muted">variant of #{originalRank ?? "?"}</span>;
  }
  if (rank === null) return null;
  return (
    <span className="tabular text-sm font-semibold text-primary">
      {clip.score === null ? `#${rank}` : `#${rank} · ${clip.score.toFixed(1)}`}
    </span>
  );
}

/** A person changed this clip after the AI made it (in the editor or the chat). */
function EditedPill({ clip }: { clip: ClipView }) {
  if (!clip.edited) return null;
  return (
    <span className="rounded-full border-[1.5px] border-blue bg-surface px-2 py-0.5 text-[11px] font-semibold text-primary"
          title={`Changed after the AI made it (version ${clip.version ?? "?"}). The score is the AI version's.`}>
      Edited
    </span>
  );
}

/** One result: 9:16 player on void, rank + score, part + length, reason, TikTok caption, actions. */
export function ClipCard({ jobId, clip, rank, originalRank, onEdit, onVariant, compact = false, onPausedAt }: Props) {
  const [hover, setHover] = useState(false);
  const [copied, setCopied] = useState(false);
  const ready = clip.status === "ready" || clip.status === "updating";
  // an edit is saved at once, its MP4 takes a couple of minutes: meanwhile the card plays the edit live
  const live = clip.status === "updating";
  const length = `${Math.round(clip.length)}s`;

  async function copy() {
    await navigator.clipboard?.writeText(clip.tiktok_caption);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <Card
      data-testid="clip-card"
      data-clip={clip.clip_id}
      selected={hover && ready}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      className="flex min-w-0 flex-col gap-3 p-3"
    >
      <div className="flex h-6 items-center justify-between">
        <span className="flex items-center gap-2">
          <Badge clip={clip} rank={rank} originalRank={originalRank} />
          <EditedPill clip={clip} />
        </span>
        {clip.trend ? (
          <span className="rounded-full border-[1.5px] border-purple bg-surface px-2 py-0.5 text-[11px] font-semibold text-primary"
                title="Cut like this week's top TikToks in the genre: their pace and length, still on the beat">
            TikTok trend · {length}
          </span>
        ) : clip.ai_pick && (
          <span className="rounded-full bg-yellow px-2 py-0.5 text-[11px] font-bold text-void">AI&apos;s pick · {length}</span>
        )}
      </div>
      <div data-testid="clip-frame" style={{ aspectRatio: `${clip.width ?? 1080} / ${clip.height ?? 1920}` }}
           className={`relative mx-auto max-w-full overflow-hidden rounded-lg bg-void ${
        (clip.width ?? 1080) > (clip.height ?? 1920) ? "w-full" : compact ? "h-44" : "h-[min(52vh,460px)]"}`}>
        {live ? (
          <LivePreview jobId={jobId} clipId={clip.clip_id} version={clip.version ?? 0} onPausedAt={onPausedAt} />
        ) : ready && clip.video_url ? (
          <video src={clip.video_url} controls preload="metadata" playsInline className="h-full w-full object-contain"
                 onPause={(e) => onPausedAt?.(clip.clip_id, e.currentTarget.currentTime)}
                 onPlay={() => onPausedAt?.(clip.clip_id, null)} />
        ) : (
          <div className="grid h-full place-items-center text-xs text-muted">
            {clip.status === "failed" ? "Couldn't render this clip" : ready ? "No preview" : (
              <span className="flex items-center gap-2">
                <span className="h-2 w-2 animate-pulse rounded-full bg-purple" />
                Rendering…
              </span>
            )}
          </div>
        )}
      </div>
      <div className="text-xs text-muted">
        {PART_LABEL[clip.part]}
        {!clip.ai_pick && !clip.trend && ` · ${length}`}
        {clip.trend && clip.trend_fit && (
          <span className="ml-2 text-[11px] text-muted" title={(clip.trend_notes ?? []).join("\n")}>
            matches {clip.trend_fit} winning patterns
          </span>
        )}
      </div>
      {!compact && (
        <>
          <p className="text-sm leading-snug text-primary">{clip.reason}</p>
          <div className="flex items-start gap-2 rounded-lg bg-panel p-2">
            <p className="min-w-0 flex-1 break-words text-xs text-muted">{clip.tiktok_caption}</p>
            <button type="button" aria-label="Copy caption" onClick={copy}
                    className="shrink-0 rounded-md bg-control px-2 py-1 text-[11px] text-primary hover:bg-subtle">
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={BTN} disabled={!ready} onClick={() => onEdit(clip.clip_id)}>Edit</button>
            <a className={`${BTN} inline-flex items-center ${ready && !live ? "" : "pointer-events-none text-muted"}`}
               href={downloadUrl(jobId, clip.clip_id)} aria-disabled={!ready || live}
               title={live ? "The MP4 of this edit is rendering; the card already plays it" : undefined}>
              {live ? "Preparing MP4…" : "Download"}
            </a>
            <button type="button" className={BTN} disabled={!ready} onClick={() => onVariant(clip.clip_id)}>
              Make another version
            </button>
          </div>
        </>
      )}
    </Card>
  );
}
