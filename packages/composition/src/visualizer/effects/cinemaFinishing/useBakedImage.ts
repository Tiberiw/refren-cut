// Bake RGBA bytes into a PNG data URL once per render worker, and hold the first frame until it's decoded,
// so the preview and the MP4 both show it from frame 0.
import { useLayoutEffect, useState } from "react";
import { continueRender, delayRender } from "remotion";

const urls = new Map<string, string>();
const ready = new Set<string>();

export function useBakedImage(key: string, w: number, h: number, build: () => Uint8ClampedArray<ArrayBuffer>): string | null {
  const [, setTick] = useState(0);
  if (!urls.has(key) && typeof document !== "undefined") {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    c.getContext("2d")!.putImageData(new ImageData(build(), w, h), 0, 0);
    urls.set(key, c.toDataURL("image/png"));
  }
  const url = urls.get(key) ?? null;
  useLayoutEffect(() => {
    if (!url || ready.has(key)) return;
    const handle = delayRender(`bake ${key}`);
    const img = new Image();
    const done = () => { ready.add(key); setTick((n) => n + 1); continueRender(handle); };
    img.onload = done;
    img.onerror = done;
    img.src = url;
  }, [key, url]);
  return url;
}

const glows = new Map<string, string | null>();

/** Bake an image's halation glow once (pass B on the still object): load it, read it at quarter resolution, run
 *  `process`, keep the result as a data URL. Null while loading and on any failure (no glow, never a broken frame). */
export function useBakedGlow(src: string | null, key: string, w: number, h: number,
                             process: (rgba: Uint8ClampedArray) => Uint8ClampedArray<ArrayBuffer>): string | null {
  const id = `${src}|${key}`;
  const [, setTick] = useState(0);
  useLayoutEffect(() => {
    if (!src || glows.has(id)) return;
    const handle = delayRender(`glow ${src}`);
    const img = new Image();
    img.crossOrigin = "anonymous";
    const finish = (url: string | null) => { glows.set(id, url); setTick((n) => n + 1); continueRender(handle); };
    img.onload = () => {
      try {
        const c = document.createElement("canvas");
        c.width = w;
        c.height = h;
        const ctx = c.getContext("2d")!;
        ctx.drawImage(img, 0, 0, w, h);
        ctx.putImageData(new ImageData(process(ctx.getImageData(0, 0, w, h).data), w, h), 0, 0);
        finish(c.toDataURL("image/png"));
      } catch {
        finish(null); // e.g. a cross-origin image without CORS: no glow
      }
    };
    img.onerror = () => finish(null);
    img.src = src;
  }, [id, src, w, h, process]);
  return src ? glows.get(id) ?? null : null;
}
