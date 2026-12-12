import type { JobView } from "@/lib/api";

const W = 1000;
const H = 120;
const MID = 70;

/** At most ~120 visible dots: every beat if sparse, else every 2nd / 4th (bars) / 8th. */
export function beatDots(beats: number[], max = 120): number[] {
  let step = 1;
  while (beats.length / step > max && step < 16) step *= 2;
  return beats.filter((_, i) => i % step === 0);
}

/** Song overview: purple waveform drawing in left to right, sections as surface bands with labels,
 *  yellow beat dots on the centre line, a blue scan line while analysis runs. SVG (scales, no canvas). */
export function LiveWaveform({ song, scanning }: { song: JobView["song"]; scanning: boolean }) {
  const peaks = song?.peaks ?? [];
  const dur = song?.duration || 1;
  const x = (t: number) => (t / dur) * W;
  const bw = peaks.length ? W / peaks.length : 0;
  return (
    <div className="relative h-32 w-full overflow-hidden rounded-xl border border-subtle bg-panel">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="absolute inset-0 h-full w-full"
           role="img" aria-label="Song waveform">
        {song?.sections.map((s, i) => (
          <g key={i}>
            <rect x={x(s.start)} y={0} width={Math.max(0, x(s.end) - x(s.start))} height={H}
                  fill="var(--color-surface)" opacity={s.label.includes("chorus") ? 1 : 0.45}
                  stroke="var(--color-subtle)" strokeWidth={1} vectorEffect="non-scaling-stroke" />
          </g>
        ))}
        <g className="wave-draw">
          {peaks.map((p, i) => {
            const h = Math.max(1, p * (MID - 8));
            return <rect key={i} x={i * bw} y={MID - h} width={Math.max(0.5, bw * 0.7)} height={h * 1.6}
                         fill="var(--color-waveform)" />;
          })}
        </g>
      </svg>
      {beatDots(song?.beats ?? []).map((b, i) => (
        <span key={i} className="beat-dot absolute h-1.5 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-yellow"
              style={{ left: `${(b / dur) * 100}%`, top: `${(MID / H) * 100}%`,
                       animationDelay: `${Math.min(1.5, (b / dur) * 1.5)}s` }} />
      ))}
      {song?.sections.map((s, i) => (
        <span key={i} className="absolute top-1.5 truncate px-1.5 text-[10px] uppercase tracking-wider text-muted"
              style={{ left: `${(s.start / dur) * 100}%`, width: `${((s.end - s.start) / dur) * 100}%` }}>
          {s.label}
        </span>
      ))}
      {!song && (
        <div className="absolute inset-0 grid place-items-center text-xs text-muted">Listening to the song…</div>
      )}
      {scanning && <div data-testid="scan-line" className="scan-line absolute inset-y-0 w-[1.5px] bg-blue" />}
    </div>
  );
}
