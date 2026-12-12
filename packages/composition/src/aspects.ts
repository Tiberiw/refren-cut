// Width/height of each footage proxy, so the 9:16 crop can centre on the subject.
import { getVideoMetadata } from "@remotion/media-utils";
import { useEffect, useState } from "react";
import { continueRender, delayRender } from "remotion";

const cache = new Map<string, Promise<number>>();

function aspectOf(src: string): Promise<number> {
  let p = cache.get(src);
  if (!p) {
    p = getVideoMetadata(src)
      .then((m) => m.width / m.height)
      .catch(() => 16 / 9);
    cache.set(src, p);
  }
  return p;
}

/** src → width/height; unknown sources default to 16:9 until loaded. */
export function useAspects(srcs: string[]): Record<string, number> {
  const key = [...new Set(srcs)].sort().join("|");
  const [aspects, setAspects] = useState<Record<string, number>>({});
  const [handle] = useState(() => delayRender("footage metadata"));
  useEffect(() => {
    let alive = true;
    const list = key ? key.split("|") : [];
    Promise.all(list.map(async (s) => [s, await aspectOf(s)] as const)).then((pairs) => {
      if (alive) setAspects(Object.fromEntries(pairs));
      continueRender(handle);
    });
    return () => {
      alive = false;
    };
  }, [key, handle]);
  return aspects;
}
