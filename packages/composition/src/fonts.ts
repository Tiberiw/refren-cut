// Caption fonts from the pool (fonts/fonts.json), loaded with FontFace so the first rendered
// frame already uses the right font.
import { useEffect, useState } from "react";
import { continueRender, delayRender } from "remotion";
import pool from "../../../fonts/fonts.json";

export interface FontEntry {
  family: string;
  file: string;
  size: number;
  moods?: string[];
}

export const FONTS: FontEntry[] = (pool as { fonts: FontEntry[] }).fonts;
export const DEFAULT_FONT = "Poppins ExtraBold";

export function fontEntry(family: string): FontEntry {
  return FONTS.find((f) => f.family === family) ?? FONTS.find((f) => f.family === DEFAULT_FONT)!;
}

const loading = new Map<string, Promise<void>>();

function load(entry: FontEntry, fontBase: string): Promise<void> {
  const key = `${fontBase}|${entry.family}`;
  let p = loading.get(key);
  if (!p) {
    const face = new FontFace(entry.family, `url("${fontBase}/${entry.file}")`);
    p = face.load().then((f) => {
      document.fonts.add(f);
    });
    loading.set(key, p);
  }
  return p;
}

/** Loads the font and holds the render until it is ready. Returns true once loaded. */
export function useFont(family: string, fontBase: string): boolean {
  const entry = fontEntry(family);
  const [ready, setReady] = useState(false);
  const [handle] = useState(() => delayRender(`font ${entry.family}`));
  useEffect(() => {
    let alive = true;
    load(entry, fontBase)
      .catch((e) => console.error(`Font ${entry.family} failed to load`, e))
      .finally(() => {
        if (alive) setReady(true);
        continueRender(handle);
      });
    return () => {
      alive = false;
    };
  }, [entry, fontBase, handle]);
  return ready;
}
