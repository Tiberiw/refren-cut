"use client";

import { useEffect, useState } from "react";

/** Small purple waveform of an audio file, decoded in the browser. Renders nothing until decoded. */
export function MiniWaveform({ file, bars = 90 }: { file: File; bars?: number }) {
  const [peaks, setPeaks] = useState<number[] | null>(null);
  const [duration, setDuration] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    if (typeof AudioContext === "undefined" || !file.arrayBuffer) return;
    (async () => {
      try {
        const ctx = new AudioContext();
        const buf = await ctx.decodeAudioData(await file.arrayBuffer());
        const data = buf.getChannelData(0);
        const step = Math.floor(data.length / bars);
        const out: number[] = [];
        for (let i = 0; i < bars; i++) {
          let max = 0;
          for (let j = i * step; j < (i + 1) * step; j += 64) max = Math.max(max, Math.abs(data[j]));
          out.push(max);
        }
        const top = Math.max(...out, 1e-6);
        if (!cancelled) {
          setPeaks(out.map((v) => v / top));
          setDuration(buf.duration);
        }
        void ctx.close();
      } catch {
        /* not decodable here; the file name is enough */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [file, bars]);

  if (!peaks) return null;
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-8 flex-1 items-center gap-[2px]">
        {peaks.map((p, i) => (
          <span key={i} className="w-[2px] rounded-full bg-waveform" style={{ height: `${Math.max(8, p * 100)}%` }} />
        ))}
      </div>
      {duration !== null && (
        <span className="tabular text-xs text-muted">
          {Math.floor(duration / 60)}:{String(Math.round(duration % 60)).padStart(2, "0")}
        </span>
      )}
    </div>
  );
}
