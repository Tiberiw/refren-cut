"use client";

import { useEffect } from "react";
import { type FontEntry, fontUrl } from "./api";

const loaded = new Set<string>();

/** Register every pool font with the browser (FontFace API) so previews render in the real font. */
export function useFontFaces(fonts: FontEntry[]) {
  useEffect(() => {
    if (typeof FontFace === "undefined" || typeof document === "undefined") return;
    for (const f of fonts) {
      if (loaded.has(f.family)) continue;
      loaded.add(f.family);
      const face = new FontFace(f.family, `url(${fontUrl(f.file)})`);
      face
        .load()
        .then((ff) => document.fonts.add(ff))
        .catch(() => loaded.delete(f.family));
    }
  }, [fonts]);
}
