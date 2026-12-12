"use client";

import { create } from "zustand";

/** Playback position in clip seconds. The Stage drives it while playing; the timeline scrubs it. */
export const usePlayhead = create<{
  t: number;
  playing: boolean;
  seek(t: number): void;
  setPlaying(on: boolean): void;
}>()((set) => ({
  t: 0,
  playing: false,
  seek: (t) => set({ t: Math.max(0, t) }),
  setPlaying: (playing) => set({ playing }),
}));
