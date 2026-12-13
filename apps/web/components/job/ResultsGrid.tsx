"use client";

import type { ClipView, JobView } from "@/lib/api";
import { ClipCard } from "./ClipCard";

type Props = {
  job: JobView;
  onEdit: (clipId: string) => void;
  onVariant: (clipId: string) => void;
  compact?: boolean;
  onPausedAt?: (clipId: string, t: number | null) => void;
};

/** Display order: arrival order until sorted; then originals by score desc (null last), each followed by its
 *  variants. Ranks count originals only. */
export function orderClips(job: JobView): { clip: ClipView; rank: number | null; originalRank: number | null }[] {
  const originals = job.clips.filter((c) => !c.variant_of);
  if (job.sorted) {
    originals.sort((a, b) => (b.score ?? -Infinity) - (a.score ?? -Infinity));
  }
  const rankOf = new Map(originals.map((c, i) => [c.clip_id, i + 1]));
  const out: { clip: ClipView; rank: number | null; originalRank: number | null }[] = [];
  for (const o of originals) {
    out.push({ clip: o, rank: job.sorted ? rankOf.get(o.clip_id)! : null, originalRank: null });
    for (const v of job.clips.filter((c) => c.variant_of === o.clip_id)) {
      out.push({ clip: v, rank: null, originalRank: job.sorted ? rankOf.get(o.clip_id)! : null });
    }
  }
  return out;
}

export function ResultsGrid({ job, onEdit, onVariant, compact = false, onPausedAt }: Props) {
  const items = orderClips(job);
  return (
    <div className={compact ? "grid grid-cols-4 gap-3" : "grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-4"}>
      {items.map(({ clip, rank, originalRank }) => (
        <ClipCard key={clip.clip_id} jobId={job.id} clip={clip} rank={rank} originalRank={originalRank}
                  onEdit={onEdit} onVariant={onVariant} compact={compact} onPausedAt={onPausedAt} />
      ))}
    </div>
  );
}
