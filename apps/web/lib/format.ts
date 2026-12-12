import type { Part } from "@composition/types";

/** 47.2 → "0:47" */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export const PART_LABEL: Record<Part, string> = {
  prechorus_chorus: "Pre-chorus + chorus",
  chorus: "Chorus",
  hook: "Hook",
  verse: "Verse",
  bridge: "Bridge",
};

/** 4.4 s at 30 fps → "00:04.12" (minutes:seconds.frames). */
export function timecode(seconds: number, fps: number): string {
  const totalFrames = Math.round(Math.max(0, seconds) * fps);
  const f = totalFrames % fps;
  const s = Math.floor(totalFrames / fps);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(Math.floor(s / 60))}:${pad(s % 60)}.${pad(f)}`;
}
