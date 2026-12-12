# Architecture

Everything runs on one laptop: the Next.js UI, the FastAPI backend and ffmpeg. The AI runs in external APIs, so no GPU and no training.

**Main idea:** the LLM makes the creative choices (which moment, what length, what style, which kind of shots). Code does everything that must be exact (beats, cuts, timing, captions). That way the LLM can't produce a broken clip.

## Diagram

```mermaid
flowchart TD
    UI[Next.js UI<br/>upload · progress · results] -->|REST + polling| API[FastAPI<br/>jobs in memory]
    API --> PIPE[pipeline.py<br/>runs the steps in order]

    subgraph ANALYSIS[1. Analysis]
        A1[allin1 on Replicate<br/>beats, downbeats, chorus]
        A2[ElevenLabs<br/>time of every lyric word]
        A3[Gemini watches footage<br/>shots, subject position, tags]
        A4[ffmpeg motion scan<br/>energy per second]
    end

    PIPE --> ANALYSIS --> P[2. Planner - LLM<br/>moment, length, style, shot preference, reason]
    P --> R[3. Render - code<br/>cuts on beats, crop, zoom, captions, ffmpeg]
    R --> OUT[Ranked clips<br/>out/job_id/]
    OUT --> UI
    R -. nice to have .-> J[Judge - LLM<br/>score + one retry]
    J -.-> P
```

## Steps

1. **Upload.** UI sends song, lyrics text and footage. API saves them to `data/<job_id>/`, creates the job in a dict and runs the pipeline in a background task.
2. **Analysis.** Run in parallel where easy.
   - allin1 gives BPM, beats, beat positions, downbeats and sections.
   - ElevenLabs gives start and end time per lyric word.
   - Gemini gives a list of shots with time range, score, subject position and tags. If it fails, use the motion scan only.
   - ffmpeg motion scan gives footage energy over time.
   - If allin1 finds no chorus, use the most repeated block of lyric lines.
3. **Planner (LLM).** Gets the candidate start times (chorus downbeats) with the lyric line at each, plus the shot list summary and the editing rules. Returns one small plan per clip (see below). Bad JSON → retry once → default plan.
4. **Build project + render (code).** For each plan:
   - Snap the start to the chosen downbeat.
   - Build cut times from the style (calm = 2 bars, normal = 1 bar in chorus, hype = half bars in chorus).
   - Fill each cut with the best unused shot that matches the preferred tags. Strongest shot first.
   - Crop 9:16 around `subject_x`.
   - Effects pass (LLM, `prompts/effects.md`): gets the cut times and beat events (kicks, snares, vocal shouts, drop, pre-chorus) and returns effect events. Code clamps every value to the limits in `editing-rules.md`. Until this exists, use a fixed punch-in on every cut.
   - Add karaoke captions from the word timings, in the job's caption style (`caption-style.md`), then the song audio.
   - Save everything as `out/<job_id>/<clip_id>/project.json` (copy as `project.v0.json`), apply the colour grade last, and render only from that file with ffmpeg. 
5. **Results.** Clips in the planner's order, with reason and TikTok caption.
6. **Judge (nice to have, after 17:00).** LLM scores each rendered clip. Below the threshold, re-plan once. Only then wrap the pipeline in LangGraph.
7. **Editor.** The author opens a clip, changes `project.json` through editor actions, and re-renders (540p preview, 1080p on export). See `editor.md`.

## What the planner returns

The only structured LLM output. One Pydantic model.

```json
{
  "clips": [
    {
      "why": "Ultimul refren are cea mai mare energie și începe direct cu versul principal.",
      "start": 47.21,
      "length": 15,
      "style": "hype",
      "prefer_tags": ["artist_face", "crowd"],
      "reason_ro": "Începe direct pe refren, cu cel mai energic moment din concert.",
      "tiktok_caption_ro": "Refrenul care nu-ți iese din cap #muzica #romania #noaptea"
    }
  ]
}
```

`start` must be one of the candidates we sent; code snaps it anyway. `style` is one of `calm`, `normal`, `hype`. `length` is 15 or 30.

## Jobs

Stored in a Python dict, lost on restart, which is fine for a demo. States: `queued → analysing → planning → rendering → done` (or `failed` with a readable message). UI polls `GET /jobs/{id}` every 2 s.
