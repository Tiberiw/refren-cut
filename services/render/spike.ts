// Task 2 gate: how long does one 30 s 1080x1920 clip take to render?
// Usage: npx tsx services/render/spike.ts <props.json> <out.mp4> [concurrency]
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const [propsPath, outPath, conc] = process.argv.slice(2);
if (!propsPath || !outPath) throw new Error("usage: spike.ts <props.json> <out.mp4> [concurrency]");
const inputProps = JSON.parse(readFileSync(propsPath, "utf-8"));
const concurrency = conc ? Number(conc) : null;

const t0 = Date.now();
const serveUrl = await bundle({ entryPoint: path.resolve(here, "../../packages/composition/src/index.ts") });
const t1 = Date.now();
const composition = await selectComposition({ serveUrl, id: "Clip", inputProps });
await renderMedia({ composition, serveUrl, codec: "h264", crf: 18, audioCodec: "aac", outputLocation: outPath, inputProps, concurrency, overwrite: true });
const t2 = Date.now();
console.log(JSON.stringify({
  clip_seconds: composition.durationInFrames / composition.fps,
  bundle_ms: t1 - t0,
  render_ms: t2 - t1,
  concurrency: concurrency ?? "default",
  cpus: os.cpus().length,
}));
