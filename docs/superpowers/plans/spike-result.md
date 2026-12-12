# Remotion render spike (Task 2)

Measured 12 Dec, ~14:00, on the WSL laptop (20 logical CPUs), with the real `Clip` composition
(not a throwaway spike): 30 s, 1080×1920, 30 fps, H.264 crf 18 + AAC, 23 shots, 11 effects, film look with grain,
karaoke captions. Footage: synthetic 1920×1080 short-GOP proxies (real footage still to come).

| Concurrency | Bundle (once) | Render 30 s clip |
| --- | --- | --- |
| Remotion default (half the cores) | 14 s | 99 s |
| 20 (= CPU count) | 11 s | **41 s** |

**Decision: continue with Remotion** (≤ 75 s per 30 s clip). The render service uses `concurrency = CPU count`
(override with `RENDER_CONCURRENCY`). 4 clips of 30 s ≈ 3 min.

To do: re-run with real footage from `library/`
(`npx tsx services/render/spike.ts <props.json> <out.mp4> <concurrency>`) and on the demo laptop.
