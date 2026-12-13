// Render service: POST /render {project, assetBase, fontBase, outPath} → MP4 at outPath.
// Bundles the composition once at startup and renders one clip at a time.
import { bundle } from "@remotion/bundler";
import { ensureBrowser, renderMedia, selectComposition } from "@remotion/renderer";
import express from "express";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { withRetry } from "./retry";

const here = path.dirname(fileURLToPath(import.meta.url));
const ENTRY = path.resolve(here, "../../../packages/composition/src/index.ts");
const PORT = Number(process.env.RENDER_PORT ?? 3100);
// Spike (Task 2): Remotion's default (half the cores) took 99 s per 30 s clip; all cores took 41 s.
const CONCURRENCY = Number(process.env.RENDER_CONCURRENCY ?? os.cpus().length);

// The headless browser only loads our own local API (footage, song, fonts). Fonts load through FontFace,
// which needs CORS; the API allows only the web app's origin, so the renderer skips the CORS check.
const chromiumOptions = { disableWebSecurity: true };
// A failed render is tried once more (see retry.ts: network-change drops in the headless browser).
const ATTEMPTS = 2;

let serveUrl: Promise<string> | null = null;
function getServeUrl(): Promise<string> {
  serveUrl ??= bundle({ entryPoint: ENTRY, onProgress: () => undefined }).catch((e) => {
    serveUrl = null; // retry on the next request
    throw e;
  });
  return serveUrl;
}

// One render at a time: each job waits for the previous one.
let queue: Promise<unknown> = Promise.resolve();

interface RenderBody {
  project: { length: number; fps: number } & Record<string, unknown>;
  assetBase: string;
  fontBase: string;
  outPath: string;
}

async function render(body: RenderBody): Promise<number> {
  const started = Date.now();
  const url = await getServeUrl();
  const inputProps = { project: body.project, assetBase: body.assetBase, fontBase: body.fontBase };
  const composition = await selectComposition({ serveUrl: url, id: "Clip", inputProps, chromiumOptions });
  await renderMedia({
    composition,
    serveUrl: url,
    codec: "h264",
    crf: 18,
    audioCodec: "aac",
    outputLocation: body.outPath,
    inputProps,
    concurrency: CONCURRENCY,
    overwrite: true,
    chromiumOptions,
  });
  return Date.now() - started;
}

const app = express();
app.use(express.json({ limit: "20mb" }));

app.get("/health", async (_req, res) => {
  res.json({ ok: true, bundled: serveUrl !== null });
});

app.post("/render", async (req, res) => {
  const body = req.body as Partial<RenderBody>;
  if (!body?.project || !body.assetBase || !body.fontBase || !body.outPath) {
    res.status(400).json({ ok: false, error: "Body needs project, assetBase, fontBase and outPath" });
    return;
  }
  const job = queue.then(() => withRetry(() => render(body as RenderBody), ATTEMPTS,
    (e) => console.error(`render failed, retrying once: ${e instanceof Error ? e.message.slice(0, 200) : e}`)));
  queue = job.catch(() => undefined);
  try {
    const ms = await job;
    console.log(`rendered ${body.outPath} in ${ms} ms`);
    res.json({ ok: true, ms });
  } catch (e) {
    const error = e instanceof Error ? e.message : String(e);
    console.error(`render failed: ${error}`);
    res.status(500).json({ ok: false, error });
  }
});

// A failed render must never take the whole service down (Remotion can reject a second, unawaited
// promise, e.g. when the browser download fails with no network); log it and keep serving.
process.on("unhandledRejection", (e) => console.error("unhandled rejection (service stays up):", e));
process.on("uncaughtException", (e) => console.error("uncaught exception (service stays up):", e));

app.listen(PORT, (err?: Error) => {
  // Express 5 hands a listen error (e.g. port taken by an older service) to this callback; without
  // this check the service printed "ready" and quietly exited, leaving the old one serving renders.
  if (err) {
    console.error(`render service could not listen on port ${PORT}: ${err.message}`);
    process.exit(1);
  }
  console.log(`render service on http://localhost:${PORT}, bundling composition…`);
  // Get the headless browser now, not during the first render (it is a ~130 MB download the first time).
  ensureBrowser()
    .then(() => console.log("headless browser ready"))
    .catch((e) => console.error("headless browser missing (run `npx remotion browser ensure` with internet):", e));
  getServeUrl()
    .then(() => console.log("composition bundled, ready"))
    .catch((e) => console.error("bundle failed", e));
});
