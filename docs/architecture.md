# Architecture

Everything runs on one laptop: the Next.js UI, the FastAPI backend, the Node render service and ffmpeg. The AI runs in external APIs, so no GPU and no training.

**Main idea:** Gemini makes the creative choices (which moment, what length, what style, which kind of shots, the ranking). Code does everything that must be exact (beats, cuts, timing, captions, limits). That way the LLM can't produce a broken clip.

**Rendering:** one Remotion composition (`packages/composition`) draws a `project.json`. The editor shows it live in the Remotion Player; the render service renders the same composition to MP4. What you see in the editor is what you download.

## Diagram

```mermaid
flowchart TD
    UI[Next.js UI<br/>new job · live progress · results · editor] -->|REST + polling| API[FastAPI<br/>jobs in memory]
    API --> PIPE[pipeline.py]

    subgraph ANALYSIS[1. Analysis]
        A0[ffmpeg<br/>proxies, thumbnails, motion]
        A1[allin1 on Replicate<br/>beats, downbeats, sections]
        A2[ElevenLabs<br/>vocals + time of every lyric word]
        A3[Gemini watches footage<br/>shots, subject position, tags]
    end

    PIPE --> ANALYSIS --> P[2. Planner - Gemini<br/>4 plans: part, start, length, style, tags, reason]
    P --> B[3. Build project.json - code<br/>cuts on beats, shots, crop, effect pack, look, captions]
    B --> R[4. Render service - Remotion<br/>MP4 per clip, one by one]
    R --> J[5. Judge - Gemini<br/>score + reason, final sort]
    J --> UI
    UI -->|editor edits project.json| B
```

## Steps

1. **Upload.** UI sends song, lyrics, footage, clip length and caption style. API saves inputs to `data/<job_id>/`, creates the job and runs the pipeline in the background. Only one job runs at a time.
2. **Prepare.** ffmpeg makes the song WAV, one full-length proxy per footage file (1080 px long side, short GOP, no audio) and shot thumbnails into `out/<job_id>/`.
3. **Analysis** (in parallel where easy).
   - allin1: BPM, beats, beat positions, downbeats, sections. Fails → librosa beats.
   - ElevenLabs: isolated vocals, start/end of every lyric word, vocal peaks.
   - Gemini: shots with time range, score, subject position and tags. Fails → motion scan shots.
   - No chorus found → the most repeated block of lyric lines is the chorus.
   - Markers: kicks = beats 1 and 3, snares = beats 2 and 4, vocal peaks from the isolated vocals.
4. **Planner (Gemini).** Gets the candidate moments (section starts on downbeats, with the lyric line at each), a shot summary and the editing rules. Returns 4 plans. Code validates: starts snap to candidates, clips 1–3 get the user's length, clip 4 is 20–50 s, at most 3 clips per part. Bad JSON → retry once → default plans.
5. **Build project (code).** For each plan: fit the window to downbeats, cut times from the style, fill cuts with the best unused shots, crop around the subject, effect pack and look (different per clip), captions in the job's caption style, random fades. Save `out/<job_id>/<clip_id>/project.v0.json` and `project.json`.
6. **Render.** The render service renders each `project.json` to `clip.mp4` as soon as it is built, so clips appear one by one.
7. **Judge (Gemini).** Watches each clip and returns a score 0–10 and an English reason. Once all 4 are judged, Results sorts by score.
8. **Editor.** Slider-type edits run in the browser (pure TS functions, instant preview); Save sends `project.json` to the API, which re-validates, writes a new version and re-renders. Move moment, length, style, reset and "make another version" are server actions. See `editor.md`.

## What the planner returns

```json
{
  "clips": [
    {
      "why": "The last chorus has the most energy and starts right on the main line.",
      "part": "chorus",
      "start": 47.21,
      "length": 30,
      "style": "hype",
      "prefer_tags": ["artist_face", "crowd"],
      "reason": "Opens straight on the chorus with the most energetic studio take.",
      "tiktok_caption": "Refrenul care nu-ți iese din cap #muzica #romania"
    }
  ]
}
```

`part` is one of `prechorus_chorus`, `chorus`, `hook`, `verse`, `bridge`. `style` is `calm`, `normal` or `hype`. Clips 1–3 use the user's length; clip 4 is the AI's pick (20–50 s).

## Jobs

Stored in a Python dict, lost on restart, which is fine for a demo. States: `analysing → planning → rendering → judging → done` (or `failed` with a readable message). UI polls `GET /jobs/{id}` every 2 s. The full `JobView` shape is in the plan.
