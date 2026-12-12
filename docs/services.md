# External services

Total budget for the event: about $10–20.

| Service | Used for | Cost | Key in `.env` |
| --- | --- | --- | --- |
| Replicate (allin1) | Beats, downbeats, chorus. Required | ~$0.10 per song | `REPLICATE_API_TOKEN` |
| ElevenLabs | Lyric word timing, vocal isolation | Free tier | `ELEVENLABS_API_KEY` |
| Gemini Flash (`gemini-3.8-flash`) | Footage analysis, planner, judge, effects, watching benchmark TikToks | A few dollars | `GEMINI_API_KEY`, `GEMINI_MODEL` |
| Apify (`clockworks/tiktok-scraper`) | TikTok benchmark: top TikToks for a genre (stats, MP4, cover). Optional | Paid per result; check the Apify console after a scan | `APIFY_TOKEN` (or `APIFY_API_KEY`) |
| Langfuse Cloud (optional) | Nicer traces than the debug folder; add only if it takes under 15 min | Free tier | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` |
| ffmpeg | Proxies, thumbnails, song WAV, motion scan | Free, local | none |
| Remotion | Editor preview (Player) and MP4 render (render service) | Free for teams ≤ 3; a buyer needs a company licence | none |

Which lane needs which key: lane A needs Gemini + ElevenLabs, lane B needs Replicate, lane C needs none. A laptop running full jobs needs all three.

`.env.example`:
```text
REPLICATE_API_TOKEN=
GEMINI_API_KEY=
ELEVENLABS_API_KEY=
GEMINI_MODEL=gemini-3.8-flash
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
RENDER_URL=http://localhost:3100
API_BASE=http://localhost:8000
```

## Gotchas we already know

**allin1 (Replicate)**
- Takes about 1–2 minutes per song. Run it first and in parallel with everything else.
- Sometimes detects tempo at half or double the real BPM. A fork on Replicate accepts a target BPM if that happens.
- Can label a loud pre-chorus as chorus. Cross-check with the repeated-lyrics chorus.

**ElevenLabs**
- API key permissions needed: Forced Alignment, Speech to Text, Audio Isolation. Everything else: No Access.
- Romanian and English are both supported. Test a song that mixes both before relying on it.
- Free tier requires attribution and has no commercial licence. Add an attribution line in the UI footer.
- Send lyrics as plain text. Normalise ş/ţ to ș/ț first.

**Gemini**
- Free-tier data may be used by Google to improve products. Use a paid key for the label's footage.
- Ask for JSON (`response_mime_type: application/json`) and still parse it safely (retry once, then fall back).
- Timestamps from video analysis are approximate (±1 s). Snap them to real shot boundaries/beats in code.

**Apify (TikTok benchmark)**
- One scan = one `run-sync-get-dataset-items` call (~30 s for a few videos, a few minutes for 50 with downloads), then Gemini watches the MP4s 10 per request. Cached per query for 24 h in `out/cache/benchmark/`.
- The download links in Apify's answer are signed and expire; the scan downloads MP4s and covers right away.
- Videos over 2 minutes are not watched (not short-form edits); results can include landscape videos.
- A failed scan never breaks a job: the job logs it and plans without a brief.

**ffmpeg (Windows)**
- Install with `winget install --id Gyan.FFmpeg -e`, then open a new terminal.
- Filter strings dislike Windows paths with `:` and `\`. Pass paths as separate arguments, or run with `cwd` set to the folder and use bare file names.

**Remotion**
- Seeking long footage is slow; always play the short-GOP proxies, never the original files.
- Fonts in renders must be loaded with `FontFace` + `delayRender`/`continueRender`, or the first frames render in a fallback font.

**Notepad and `.env`**
- Save as UTF-8 without BOM, otherwise the first key name breaks.
- Check it isn't saved as `.env.txt`.
