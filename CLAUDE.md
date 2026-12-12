# Refrencut

Refrencut turns a song plus a label's raw footage into ranked, ready-to-post vertical clips (TikTok, Reels, Shorts). Every clip opens on the hook, cuts on the beat and has Romanian karaoke captions timed to the singing.

Built at HACKSTAGE (Global Records, 12–13 Dec 2026), Content & Production track. Team of 3, fully vibecoded with Claude Code.

Read when relevant:
- @docs/product.md: what we build, demo scope, UI
- @docs/architecture.md: flow and who decides what
- @docs/services.md: external APIs, keys, gotchas
- @docs/editing-rules.md: what makes a clip good
- @docs/planner-spec.md: what the LLM prompt must do
- @docs/hackathon.md: rules, schedule, team split, demo script
- @docs/caption-style.md: user-chosen caption font + colours, font pool, ASS colour rules
- @docs/editor.md: human editor, project.json as the single source of truth

## Stack

| Layer | Tech |
| --- | --- |
| Frontend | Next.js + Tailwind + shadcn/ui |
| Backend | Python 3.12, FastAPI, `uv` |
| Pipeline | Plain Python functions called in order (LangGraph only if we add the judge loop) |
| LLM | Gemini Flash for everything: footage, planner, judge |
| Music structure | allin1 on Replicate |
| Lyric timing | ElevenLabs Forced Alignment |
| Footage | Gemini Flash watching the video + ffmpeg motion scan |
| Rendering | ffmpeg, ASS karaoke captions |
| Hosting | Runs on our laptops |

## Repo layout

```
refrencut/s
├── CLAUDE.md
├── docs/   
├── apps/web/            # Next.js UI
├── services/api/        # FastAPI + pipeline
│   ├── main.py          # routes
│   ├── pipeline.py      # runs the steps in order for one job
│   ├── analysis.py      # allin1, alignment, footage, motion
│   ├── planner.py       # LLM call + fallback plan
│   ├── project.py       # project.json: build from plan, edit actions, versions
│   ├── render.py        # renders project.json: cuts, effects, captions, ffmpeg
│   └── prompts/         # footage.md, planner.md, effects.md (loaded at runtime)
├── fonts/               # caption font pool + fonts.json
├── data/                # inputs (gitignored)
├── out/                 # clips + debug logs (gitignored)
└── .env.example
```

## The 8 rules

1. **No code from before 10:00 on 12 Dec.** Don't paste the old MVP scripts or any pre-written code. These docs were prepared in advance and we declare that.
2. **Never commit `.env`.** Keys live only there.
3. **Romanian text uses ș ț (comma-below), never ş ţ.** Normalise lyrics on input. Use the lyrics we're given; never transcribe them.
4. **Clip starts and cuts always land on real beats from allin1.** This is the product. Song time vs clip time: `clip_t = song_t - clip_start`.
5. **The LLM can't break a job.** If its JSON is bad, retry once, then use the default plan (first chorus, normal style). Save every prompt and response to `out/<job_id>/debug/`.
6. **Keep `main` working.** First full run by 13:00, small commits after that, code freeze at 21:00.
6. **Keep `main` working.** First full run by 13:00, small commits after that, code freeze at 21:00.
7. **Prompts live in `services/api/prompts/*.md`**, loaded at runtime, never hardcoded in Python. `docs/editing-rules.md` is the source; change the rule there first, then the prompt.
8. **Render only from `project.json`.** The AI and the editor change the same file through the same functions; every change snaps to beats and respects the limits in `editing-rules.md`.

## Commands

Fill in once the project exists.

```
cd services/api && uv run fastapi dev main.py
cd apps/web && npm run dev
```
