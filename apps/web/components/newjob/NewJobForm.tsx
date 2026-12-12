"use client";

import type { CaptionStyle } from "@composition/types";
import { useEffect, useMemo, useState } from "react";
import { CtaButton } from "@/components/ds/CtaButton";
import { DropZone } from "@/components/ds/DropZone";
import { AppMark, Header } from "@/components/ds/Header";
import { Slider } from "@/components/ds/Slider";
import { ApiError, createJob, type FontEntry, getDemo, getFonts, getLibrary, getLibraryLyrics } from "@/lib/api";
import { Pill } from "@/components/ds/Pill";
import { DEFAULT_CAPTION_STYLE } from "@/lib/captionPresets";
import { useFontFaces } from "@/lib/useFontFaces";
import { CaptionStylePanel } from "./CaptionStylePanel";
import { VisualizerPicker } from "./VisualizerPicker";
import { readDuration } from "@/lib/media";
import { DEFAULT_VISUAL_STYLES } from "./visualizerDefaults";
import { MiniWaveform } from "./MiniWaveform";

function objectUrl(f: File): string | undefined {
  return typeof URL !== "undefined" && URL.createObjectURL ? URL.createObjectURL(f) : undefined;
}

const nameOf = (f: File | string) => (typeof f === "string" ? f : f.name);

function FootageThumb({ file, onRemove }: { file: File | string; onRemove: () => void }) {
  const url = useMemo(() => (typeof file === "string" ? undefined : objectUrl(file)), [file]);
  return (
    <div className="group relative flex w-24 flex-col gap-1">
      <div className="aspect-video overflow-hidden rounded-lg border border-subtle bg-surface">
        {url && <video src={`${url}#t=1`} muted preload="metadata" className="h-full w-full object-cover" />}
      </div>
      <span className="truncate text-[11px] text-muted">{nameOf(file)}</span>
      <button
        type="button"
        aria-label={`Remove ${nameOf(file)}`}
        onClick={onRemove}
        className="absolute right-1 top-1 hidden h-5 w-5 place-items-center rounded-full bg-void/80 text-xs text-primary group-hover:grid"
      >
        ×
      </button>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">{label}</h2>
      {children}
    </section>
  );
}

export function NewJobForm({ onCreated }: { onCreated: (jobId: string) => void }) {
  const [fonts, setFonts] = useState<FontEntry[]>([]);
  const [song, setSong] = useState<File | string | null>(null); // string = a library/songs name
  const [lyrics, setLyrics] = useState("");
  const [footage, setFootage] = useState<(File | string)[]>([]); // string = a library/footage name
  const [visualStyles, setVisualStyles] = useState<string[]>(DEFAULT_VISUAL_STYLES);
  // footage length decides what Generate makes: under 20 s a 16:9 visualizer, 20-40 s a slow collage
  const [seconds, setSeconds] = useState<Record<string, number>>({});
  const keyOf = (f: File | string) => (typeof f === "string" ? `lib:${f}` : `file:${f.name}:${f.size}`);
  useEffect(() => {
    for (const f of footage) {
      const k = keyOf(f);
      if (k in seconds || typeof f === "string") continue;
      void readDuration(f).then((s) => setSeconds((cur) => ({ ...cur, [k]: s })));
    }
  }, [footage, seconds]);
  const known = footage.every((f) => keyOf(f) in seconds);
  const total = footage.reduce((n, f) => n + (seconds[keyOf(f)] ?? 0), 0);
  const band = footage.length === 0 ? "none" : !known ? "unknown" : total < 20 ? "short" : total < 40 ? "collage" : "edit";
  const visualizer = band === "none" || band === "short";
  const [placement, setPlacement] = useState<"auto" | "beside" | "behind">("auto");
  const [clipLength, setClipLength] = useState(30);
  const [style, setStyle] = useState<CaptionStyle>(DEFAULT_CAPTION_STYLE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    getFonts().then(setFonts).catch(() => setError("Can't reach the API. Is it running on port 8000?"));
  }, []);
  useFontFaces(fonts);

  const ready = !!song && lyrics.trim().length > 0 && !busy; // no footage → a music visualizer

  /** Open the finished demo job (the AI reels). Without one, fill the form from library/: first song,
   *  its matching .txt, all footage. */
  async function loadDemo() {
    setError(null);
    setNotice(null);
    try {
      const demo = await getDemo().catch(() => ({ job_id: null }));
      if (demo.job_id) {
        onCreated(demo.job_id);
        return;
      }
      const lib = await getLibrary();
      const first = lib.songs[0];
      if (!first) {
        setNotice("library/songs is empty.");
        return;
      }
      const stem = first.replace(/\.[^.]+$/, "");
      const txt = lib.lyrics.find((l) => l === `${stem}.txt`);
      setSong(first);
      setSeconds((cur) => ({ ...cur, ...Object.fromEntries(Object.entries(lib.footage_seconds ?? {})
        .map(([n, s]) => [`lib:${n}`, s])) }));
      setFootage(lib.footage);
      if (txt) setLyrics(await getLibraryLyrics(txt));
      else {
        setLyrics("");
        setNotice(`No lyrics for ${stem} in library/lyrics. Paste them below.`);
      }
    } catch {
      setError("Can't read the library. Is the API running?");
    }
  }

  async function generate() {
    if (!song) return;
    setBusy(true);
    setError(null);
    try {
      const { job_id } = await createJob({
        song, lyrics, footage, clipLength, captionStyle: style,
        ...(visualizer ? { visualStyles, symbolPlacement: placement } : {}),
      });
      onCreated(job_id);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <Header
        left={<AppMark />}
        center={<span className="text-muted">New job</span>}
        right={
          <>
          <Pill onClick={loadDemo}>Load demo</Pill>
          <CtaButton disabled={!ready} onClick={generate}>
            {busy ? "Starting…" : "Generate ▸"}
          </CtaButton>
          </>
        }
      />
      <main className="mx-auto grid w-full max-w-6xl flex-1 gap-8 p-8 lg:grid-cols-[1fr_1fr]">
        <div className="flex flex-col gap-6">
          <Field label="Song">
            <DropZone
              testId="drop-song"
              accept=".wav,.mp3"
              onFiles={([f]) => setSong(f)}
              label={song ? nameOf(song) : "Drop a .wav or .mp3, or click to browse"}
              hint={song ? "Click or drop to replace" : undefined}
            >
              <div className="flex flex-col gap-2">
                <span className="text-sm text-primary">{song ? nameOf(song) : "Drop a .wav or .mp3, or click to browse"}</span>
                {typeof song === "string" && <span className="text-xs text-muted">From library/songs</span>}
                {song && typeof song !== "string" && <MiniWaveform file={song} />}
              </div>
            </DropZone>
          </Field>
          <Field label="Lyrics">
            <DropZone
              testId="drop-lyrics"
              accept=".txt"
              onFiles={async ([f]) => setLyrics(await f.text())}
              label="Drop a .txt"
            >
              <span className="text-xs text-muted">Paste below, or drop a .txt here. Write them as sung (repeat the chorus).</span>
            </DropZone>
            <textarea
              aria-label="Lyrics"
              value={lyrics}
              onChange={(e) => setLyrics(e.target.value)}
              rows={7}
              placeholder="Ține-mă aproape…"
              className="resize-y rounded-xl border border-subtle bg-panel p-3 text-sm text-primary outline-none placeholder:text-muted focus:border-purple"
            />
          </Field>
          <Field label="Footage">
            <DropZone
              testId="drop-footage"
              accept=".mp4,.mov"
              multiple
              onFiles={(fs) => setFootage((cur) => [...cur, ...fs])}
              label="Drop .mp4 or .mov files, or click to browse"
              hint="Short clips are used as they are; long ones are split into their best shots."
            />
            {footage.length === 0 && song && (
              <p className="text-xs text-muted">No footage: Refrencut makes a music visualizer from the song and lyrics.</p>
            )}
            {footage.length > 0 && (
              <div className="flex flex-wrap gap-3">
                {footage.map((f, i) => (
                  <FootageThumb key={`${nameOf(f)}-${i}`} file={f}
                                onRemove={() => setFootage((cur) => cur.filter((_, j) => j !== i))} />
                ))}
              </div>
            )}
          </Field>
          {band === "short" && (
            <p role="status" className="rounded-md border border-subtle bg-surface px-3 py-2 text-xs text-primary">
              Less than 20 s of footage ({Math.round(total)} s). Generate will make a 16:9 lyric visualizer with a
              generated image instead; your clips won&apos;t be used.
            </p>
          )}
          {band === "collage" && (
            <p className="text-xs text-muted">
              {Math.round(total)} s of footage: Generate will make a slow collage with your clips behind the lyrics.
            </p>
          )}
          {visualizer && song && (
            <Field label="Visualizer">
              <VisualizerPicker styles={visualStyles} onStyles={setVisualStyles} placement={placement}
                                onPlacement={setPlacement} />
            </Field>
          )}
          <Field label="Clip length">
            <Slider label="Clip length" value={clipLength} min={20} max={40} step={1} onChange={setClipLength}
                    format={(v) => `${v}s`} showValue />
            <span className="text-xs text-muted">3 clips at this length, plus one where the AI picks the length.</span>
          </Field>
          {notice && <p role="status" className="rounded-lg border border-subtle bg-panel p-3 text-sm text-muted">{notice}</p>}
          {error && <p role="alert" className="rounded-lg border border-subtle bg-panel p-3 text-sm text-primary">{error}</p>}
        </div>
        <Field label="Caption style">
          <div className="rounded-xl border border-subtle bg-panel p-4">
            <CaptionStylePanel value={style} onChange={setStyle} fonts={fonts} />
          </div>
        </Field>
      </main>
    </div>
  );
}
