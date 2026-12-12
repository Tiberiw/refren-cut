# Refrencut

Refrencut turns a song plus a label's raw footage into 4 ranked, ready-to-post vertical clips (TikTok, Reels, Shorts). Every clip opens on the hook, cuts on the beat, has karaoke captions timed to the singing and its own look. A CapCut-style editor lets the author change anything the AI did, with instant preview.

Built at HACKSTAGE (Global Records, 12–13 Dec 2026), Content & Production track. Team of 3, fully vibecoded with Claude Code.

**Start here:** `docs/superpowers/specs/2026-12-12-refrencut-design.md` (the design; it wins over older docs) and `docs/superpowers/plans/2026-12-12-refrencut.md` (the plan, tasks and lanes).

Read when relevant:
- @docs/product.md: what we build, demo scope, screens
- @docs/architecture.md: flow and who decides what
- @docs/services.md: external APIs, keys, gotchas
- @docs/editing-rules.md: what makes a clip good (source for prompts and limits)
- @docs/planner-spec.md: what each Gemini prompt must do
- @docs/hackathon.md: rules, schedule, lanes, demo script
- @docs/caption-style.md: user-chosen caption font + colours, font pool
- @docs/editor.md: the editor, `project.json` as the single source of truth
- @docs/web_video_editor_ui_color_system.md: the UI design system; every screen uses its tokens and rules

## Stack

| Layer | Tech |
| --- | --- |
| Frontend | Next.js + Tailwind + shadcn/ui + zustand, Remotion Player for previews |
| Backend | Python 3.12, FastAPI, `uv`, pytest |
| Pipeline | Plain Python functions called in order |
| LLM | Gemini Flash (`gemini-3.8-flash`) for everything: footage, planner, judge, effects |
| Music structure | allin1 on Replicate (librosa fallback) |
| Lyric timing | ElevenLabs audio isolation + forced alignment |
| Footage | Gemini watching the video + ffmpeg motion scan |
| Video | Remotion composition (`packages/composition`): Player in the editor, Node render service for MP4 |
| Media prep | ffmpeg (proxies, thumbnails, motion scan) |
| Hosting | Runs on our laptops |

## Repo layout

```text
refrencut/
├── CLAUDE.md
├── package.json             # npm workspaces
├── shared/limits.json       # every numeric limit, read by Python and TS
├── docs/
├── apps/web/                # Next.js UI (lane C)
├── packages/composition/    # Remotion composition + TS types + editor edit functions
├── services/render/         # Node render service (lane B)
├── services/api/            # FastAPI + pipeline
│   ├── main.py, jobs.py, pipeline.py, llm.py, planner.py, judge.py, edits.py, lyrics.py   (lane A)
│   ├── analysis/voice.py, analysis/footage.py                                            (lane A)
│   ├── analysis/media.py, analysis/song.py, analysis/markers.py                          (lane B)
│   ├── project.py, packs.py, captions.py, render.py                                      (lane B)
│   ├── prompts/             # footage.md, planner.md, judge.md, effects.md (loaded at runtime)
│   └── tests/
├── fonts/                   # caption font pool + fonts.json
├── library/                 # test materials (gitignored except README)
├── data/                    # job inputs (gitignored)
├── out/                     # proxies, project files, clips, debug logs (gitignored)
└── .env.example
```

## The rules

1. **No code from before 10:00 on 12 Dec.** Don't paste the old MVP scripts or any pre-written code. These docs were prepared in advance and we declare that.
2. **Never commit `.env`.** Keys live only there. Stage files by name.
3. **Romanian text uses ș ț (comma-below), never ş ţ.** Normalise lyrics on input. Use the lyrics we're given; never transcribe or translate them.
4. **Clip starts and cuts always land on real beats.** This is the product. Song time vs clip time: `clip_t = song_t - song_start`.
5. **The LLM can't break a job.** If its JSON is bad, retry once, then use the code fallback. Save every prompt and response to `out/<job_id>/debug/`.
6. **Keep `main` working.** Pull with `--rebase` before committing, push after each task, run your lane's tests before pushing. Code freeze at 21:00.
7. **Prompts live in `services/api/prompts/*.md`**, loaded at runtime, never hardcoded in Python. `docs/editing-rules.md` is the source; change the rule there first, then the prompt.
8. **Render only from `project.json`.** The AI and the editor change the same file; every change snaps to beats and respects `shared/limits.json`.
9. **Stay in your lane.** Only edit files your lane owns (see the plan). Need a change elsewhere? Ask that lane. Shared contracts (`shared/`, `models.py`, `types.ts`) change only through lane A.
10. **UI uses only design-system tokens.** One accent colour per button/pill/badge, one gradient CTA per screen.

## Commands

```bash
cd services/api && uv run fastapi dev main.py      # API on :8000
cd services/api && uv run pytest -q                # Python tests
npm run dev -w apps/web                            # web on :3000
npm run start -w services/render                   # render service on :3100
npx vitest run                                     # TS tests
```
