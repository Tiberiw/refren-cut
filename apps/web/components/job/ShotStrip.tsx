import type { JobView } from "@/lib/api";

/** Thumbnails of scored shots, best first, fading in as they arrive. */
export function ShotStrip({ shots }: { shots: JobView["shots"] }) {
  const sorted = [...shots].sort((a, b) => b.score - a.score);
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(88px,1fr))] gap-2">
      {sorted.map((s) => (
        <div key={s.id} className="relative aspect-video overflow-hidden rounded-md border border-subtle bg-surface
                                   animate-[fadein_400ms_ease-out]">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={s.thumb_url} alt={`${s.id} · ${s.tags.join(", ")}`} className="h-full w-full object-cover" />
          <span className="tabular absolute bottom-1 right-1 rounded bg-void/80 px-1 text-[10px] text-primary">
            {s.score.toFixed(2)}
          </span>
        </div>
      ))}
    </div>
  );
}
