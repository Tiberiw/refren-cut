import type { TrendBrief } from "@/lib/api";

function views(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}K`;
  return String(n);
}

/** "What's winning on TikTok": the trend brief the planner and judge used, with the top 3 videos. */
export function TrendsPanel({ brief }: { brief: TrendBrief }) {
  return (
    <section className="flex flex-col gap-3 rounded-xl border border-subtle bg-panel p-4">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">What&apos;s winning on TikTok</h2>
        <span className="text-xs text-muted">
          {brief.n_videos} TikToks · {brief.query} · {brief.country}
        </span>
      </div>
      <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
        <ul className="flex flex-col gap-1.5 text-sm">
          {brief.rules.map((r) => (
            <li key={r.text} className="flex flex-wrap items-baseline gap-x-2">
              <span className="text-primary">{r.text}</span>
              <span className="text-xs text-muted">
                winners {r.winners} · others {r.others}
              </span>
            </li>
          ))}
          {brief.hashtags.length > 0 && (
            <li className="pt-1 text-xs text-muted">{brief.hashtags.join(" ")}</li>
          )}
        </ul>
        <div className="flex gap-2">
          {brief.top.map((t) => (
            <a
              key={t.url}
              href={t.url}
              target="_blank"
              rel="noreferrer"
              className="flex w-20 flex-col gap-1 text-[11px] text-muted hover:text-primary"
            >
              <div className="aspect-[9/16] overflow-hidden rounded-lg border border-subtle bg-surface">
                {t.cover_url && <img src={t.cover_url} alt="" className="h-full w-full object-cover" />}
              </div>
              <span className="truncate">@{t.author}</span>
              <span>{views(t.views)} views</span>
            </a>
          ))}
        </div>
      </div>
    </section>
  );
}
