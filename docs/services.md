# External services

Total budget for the event: about $10–20.

| Service | Used for | Cost | Key in `.env` |
| --- | --- | --- | --- |
| Replicate (allin1) | Beats, downbeats, chorus. Required | ~$0.10 per song | `REPLICATE_API_TOKEN` |
| ElevenLabs | Lyric word timing, vocal isolation | Free tier | `ELEVENLABS_API_KEY` |
| Gemini Flash | Footage analysis, planner, judge | A few dollars | `GEMINI_API_KEY` |
| Claude API (optional) | Planner/judge if Gemini underperforms | ~$0.25 per run | `ANTHROPIC_API_KEY` |
| Langfuse Cloud (optional) | Nicer traces than the debug folder; add only if it takes under 15 min | Free tier | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` |
| ffmpeg | Rendering, motion scan | Free, local | none |

`.env.example`:
```
REPLICATE_API_TOKEN=
ELEVENLABS_API_KEY=
GEMINI_API_KEY=
GEMINI_MODEL=
ANTHROPIC_API_KEY=
LLM_PROVIDER=gemini
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
CAPTION_FONT=Arial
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

**ffmpeg (Windows)**
- Install with `winget install --id Gyan.FFmpeg -e`, then open a new terminal.
- The `ass` filter dislikes Windows paths with `:` and `\`. Run ffmpeg with `cwd` set to the output folder and pass the bare file name.
- Arial on Windows has ș ț ă â î. Check captions on the first render anyway.

**Notepad and `.env`**
- Save as UTF-8 without BOM, otherwise the first key name breaks.
- Check it isn't saved as `.env.txt`.
