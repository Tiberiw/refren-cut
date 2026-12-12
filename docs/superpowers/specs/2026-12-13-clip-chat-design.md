# Design: clip chat on the Results screen (13 Dec)

The author talks to the AI about the finished clips ("make #2 calmer", "start on the last chorus", "no flashes", "swap the blurry shot at 0:05", "more crowd shots") and the AI applies the change. Agreed with the user in conversation. This is **feature 1 only**: chat edits clips. Changing the job's editing rules or the cutting engine from chat (feature 2) is out of scope.

## Why

Until now the editing rules were tuned by the team in a terminal with Claude Code. The label marketer can't do that, and the CapCut-style editor needs them to know which control does what. A chat lets them say what they want in their own words. The AI translates that into the same edits a human makes in the editor, so the rule "every edit the LLM can make, a human can make too" (`editor.md`) still holds.

## Goals

- A chat panel on the Results screen, next to the clip cards.
- Each message targets **one clip** (#1, #2, … or a variant) or **all clips**.
- The AI understands the request, asks one short question when it's ambiguous, otherwise **applies the change right away**, saves a new version and re-renders the clip. The card shows "updating", then the new MP4.
- Every applied change shows as a chip under the reply ("#2 · style → calm · look → warm") with an **Undo** button.
- When it can't do something, it says so plainly and offers the closest thing it can do.

## Non-goals

- Changing how the engine cuts (cut pace beyond calm/normal/hype, repeat rules, themed runs, colour matching), or the rules for future jobs. That's feature 2.
- Crop, speed, slip, nudge-cut and per-word caption fixes. They stay in the editor.
- Re-judging edited clips. The score stays what it was, as with editor saves today.
- Chat history kept across page reloads or server restarts.
- Streaming replies.

## Anti-goals (a failure even if it works)

- The chat produces a broken clip: an off-beat cut, a value outside `shared/limits.json`, or a shot used twice in one clip.
- The chat says it did something it didn't do.
- A Gemini failure breaks the job or a clip. Worst case is a polite "I couldn't do that, try again or use Edit".

## Approaches

| | Approach | Trade-off |
| --- | --- | --- |
| **A (picked)** | Gemini returns `{reply, ops[]}`: a short list of typed operations. Code applies each one through the same edit functions the editor uses, then `validate_project`, save, re-render. | Safe by construction (code clamps and snaps everything); each op is easy to show as a chip and to test; reuses `llm.generate_json` (schema, retry, debug log, fallback). The model can only do what an op exists for, which is exactly the scope we want. |
| B | Gemini rewrites the whole `project.json`. | Large JSON (shots, markers, captions) every turn: slow, costly, easy to corrupt; changes are hard to explain or undo; bypasses the edit rules. |
| C | Gemini function calling in a multi-turn agent loop. | More flexible, but `llm.py` is built around one JSON answer per call. All the context fits in one prompt, so the model never needs to read anything back mid-turn. Can come later if ops grow. |

## How it works

```text
UI (ChatPanel) ── POST /jobs/{id}/chat {message, target, history, at?} ──▶ API
                                                                          │
   chat.py: build prompt (clips, moments, shots, packs, looks, fonts, rules, history)
          → llm.generate_json(tag="chat-<n>", schema=ChatAnswer)  (retry once; on failure: no ops)
          → for each target clip: apply ops in order → validate_project → edits.save (new version + re-render)
                                                                          │
UI ◀── {reply, results: [{clip_id, version, previous_version, applied[], failed[]}]} ──┘
UI polls GET /jobs/{id} as today; the card shows "updating", then the new MP4.
```

- **Stateless server.** The browser keeps the conversation and sends the last ~10 turns as `history`. The server writes every prompt and response to `out/<job_id>/debug/chat-<n>.*` through `llm.generate_json`, as for every LLM call.
- **Applied immediately.** Unlike editor actions (which wait for Save), chat edits are saved at once: the Results screen has no Save button. Each message that changes a clip makes exactly one new version of it.
- **`edited_by` = "human"**, as with editor saves: the person asked for the change.

## Ops

Gemini answers with JSON (`ChatAnswer`), `why` first so it reasons before choosing:

```json
{"why": "...", "reply": "Done: #2 is calmer and warmer. ...", "ops": [
  {"clip": "c2", "op": "set_style", "value": "calm"},
  {"clip": "c2", "op": "set_look", "value": "warm"}
]}
```

One flat op shape (Gemini's response schemas handle flat objects better than unions): `{clip, op, value?, key?, at?, tags?, avoid_tags?, count?}`. `clip` is a clip id, or `"all"`, which expands to the original clips (not variants; my call: variants are the author's own experiments). An op on a clip outside the message's target fails.

Rebuild ops on a TikTok trend version (clips 4–5) rebuild it with the normal cut pace, exactly as the editor's actions do today. The prompt tells the model to warn about that.

| Op | Fields | What code does | Rebuilds the clip? |
| --- | --- | --- | --- |
| `move_moment` | `value`: song seconds | Existing action: snaps to the nearest candidate moment (its part comes with it) | yes |
| `set_length` | `value`: seconds | Existing action: clamps to `user_length`, or `ai_length` for the AI's pick | yes |
| `set_style` | `value`: calm / normal / hype | Existing action | yes |
| `set_pack` | `value`: punch / flash / cinematic / minimal | **New:** `_rebuild` with another pack (transitions and effects follow the pack) | yes |
| `set_look` | `value`: warm / cold / punchy / film | **New:** `look` = value, `adjustment` = `LOOKS[value]` | no |
| `adjust` | `key`: exposure / contrast / saturation / temperature / vignette / grain; `value`: change, e.g. +0.2 | Adds to the current value, clamped to `limits.adjustment` | no |
| `toggle_effect` | `key`: punch_in / flash / whip / shake / build_zoom; `value`: true / false | `effects_enabled[key]` | no |
| `set_fade` | `key`: in / out; `value`: seconds | Clamped to `fade_in` / `fade_out` limits | no |
| `set_transition` | `at`: clip seconds, or null = every cut; `value`: none / flash / whip / zoom | **New:** `transition_in` of the shot whose cut is nearest `at` (shot 1 has no cut and is skipped) | no |
| `swap_shot` | `at`: clip seconds, or null; `tags`, `avoid_tags`, `count` | **New** (see below) | no |
| `set_caption_style` | `key`: font / highlight / text / outline; `value` | Font must be in `fonts/fonts.json`, colours must be hex (same checks as job creation) | no |
| `set_tiktok_caption` | `value`: text | Replaces `meta.tiktok_caption` (and the card's caption); ș ț normalised | no |
| `make_variant` | | Existing "Make another version" | new clip |

No ops plus a question in `reply` = the model is asking for clarification. `undo` is not an op: the Undo button does it (below).

### Shot swap

`build_project` deliberately ignores footage tags (`project.py:233`: the clip is a camera roll, people get no priority). So "more crowd shots" can't be a rebuild; it's a swap.

- **`at` given:** replace the shot playing at clip time `at` (the slot keeps its `clip_t` and `length`, so cuts stay on beats). With `tags`, pick the best-scored matching shot; otherwise the best-scored shot.
- **`at` null, `tags` given ("more crowd"):** replace up to `count` (default: a third of the shots, at least 1) of the lowest-scored shots that don't have those tags, keeping shot 1 (the hook) unless `count` covers it.
- **`avoid_tags` ("fewer selfies"):** replace shots that have those tags, using the same picking rules.
- **A candidate must:** be a shot from the job's analysis not already used in this clip; be long enough for the slot at the slot's speed; not come from the same file as the shot before or after it; not be tagged `dark` or `blurry` unless the user asked for that. `footage_start` = the shot's start; `crop_x` = the shot's `subject_x`; `footage_duration` from `ctx.footage_durations`.
- **No candidate:** the op fails with a reason ("no unused crowd shots left"); other ops still apply.
- **Clips with no shots** (visualizer, collage): the op fails with "this clip has no footage cuts".

### Order and conflicts

- Code applies the ops in the order given. The prompt tells the model to put rebuild ops first.
- A rebuild replaces the shots. `_rebuild` already keeps grade, effect switches, fades and crops, but **earlier swaps and transitions are lost**. If a rebuild op would undo shot changes made earlier in the chat, the prompt tells the model to say so in `reply`.
- `at` times refer to the clip as the user last saw it. When a message rebuilds a clip and also has shot-level ops for it, code applies those ops to the rebuilt clip and reports them as "applied after rebuild".
- Each op is checked alone. A bad value or an op that fails goes into `failed` with a short reason; the rest still apply. If nothing applied to a clip, no version is saved.

## Prompt (`services/api/prompts/chat.md`)

Loaded at runtime with `string.Template` (rule 7). Variables:

- `$clips`: one block per clip: id, rank, part, start (song time), length, style, pack, look, fades, effects on/off, caption style, TikTok caption, then its shots: `#3 0:04.2–0:05.0 concert.mp4 [crowd, stage] score 0.71 transition zoom`.
- `$moments`: candidate moments, same format as the planner (`47.21s | chorus | "first line" | energy 0.8`).
- `$shots`: the job's shots grouped by tag with counts and the best few per tag.
- `$options`: packs and looks with one line each (from `packs.py`), fonts from `fonts.json`, colour presets from `caption-style.md`, numeric limits from `limits.json`.
- `$rules`: `docs/editing-rules.md`, so the model explains choices in house terms.
- `$target`, `$at` (the paused time of the target clip, if any), `$history`, `$message`.

It must:
- put `why` first;
- use only the ops, values, clip ids, moments and tags given;
- prefer the smallest change that does what was asked;
- ask one short question instead of guessing when the target or the change is unclear (e.g. "this one" with target "all");
- when asked for something no op can do, say so and offer the closest op without applying it;
- never claim a change it didn't put in `ops`;
- write `reply` in the language the user writes in (my call: the team and the label write Romanian or English); keep it to 1–3 sentences;
- include one example answer.

## API (lane A)

- **`POST /jobs/{job_id}/chat`**
  - Body: `{message, target: "all" | clip_id, history: [{role: "user" | "ai", text}], at?: number}`.
  - Answer: `{reply, results: [{clip_id, version, previous_version, applied: [string], failed: [string]}]}`. `applied` and `failed` are short English labels for the chips ("style → calm", "swap at 0:05 → crowd shot from concert.mp4").
  - 409 unless the job is `done` (the panel only shows then). Only one chat message runs at a time per job (a lock); a second one gets 409 "still working on the last message".
- **New action `restore`** on the existing `POST /jobs/{id}/clips/{clip}/actions/{name}` with `value` = a version number. It loads `project.v<value>.json` and saves it as a new version (and re-renders). The Undo button calls it with `previous_version`.
- **New code:** `chat.py` (prompt, ops, apply), models `ChatOp`, `ChatAnswer`, `ChatRequest`, `ChatResult` in `models.py` and `types.ts`. `edits.py` gets `set_pack` (a `pack` parameter on `_rebuild`), `swap_shots`, `set_transition_at` and `restore`, reused by the chat and available to the editor.
- **Render load:** a message to "all" saves and re-renders 4–5 clips at once. `_Renderer` runs one thread per clip; check that the render service copes with 5 at once, or queue them one by one.

## UI (lane C)

```text
+----------------------------------------------------------------+---------------------------+
| Results                                                        | CHAT                      |
|  [Trends panel]                                                | [All] [#1] [#2] [#3] [#4] |
|  +------+ +------+ +------+ +------+                           |---------------------------|
|  | #1   | | #2   | | #3   | | #4   |                           | you: make #2 calmer and   |
|  | 8.4  | | 7.9  | |updat.| | 7.1  |                           |      warmer               |
|  +------+ +------+ +------+ +------+                           | ai:  Done. #2 now cuts... |
|                                                                |  [#2 · style → calm ·     |
|                                                                |   look → warm]  Undo      |
|                                                                |---------------------------|
|                                                                | [ Ask for a change…  ] ⏎  |
+----------------------------------------------------------------+---------------------------+
```

- **`ChatPanel.tsx`**, a 360 px right column on the done Results screen (`JobScreen.tsx`), `bg-panel` with a `border-subtle` left border.
- **Target pills:** All, #1…#N by rank, then variants ("#2 v1"). Inactive/active pill styles from the design system (purple 1.5 px border when active).
- **`at`:** if the target clip's video is paused, the input shows a small "at 0:05" chip (removable) and sends `at`.
- **Messages:** the user's text and the AI's reply. Under a reply, one chip per changed clip (`bg-control`, `text-muted`), the failed ops in muted text, and an **Undo** text button per clip that calls `restore`. Undo is used once and then disabled.
- **While waiting:** a "Thinking…" line; input and Send disabled. Send is a plain `bg-control` icon button (the one gradient stays where it is).
- **Results:** the card already shows "updating" and swaps in the new MP4 through polling. The chat adds nothing there.
- `api.ts`: `sendChat(jobId, body)` and `restoreVersion(jobId, clipId, version)` (a `runAction` with "restore").

## Tests

- **Python (fake LLM):**
  - each op on a real fixture project: values clamped, transitions on the right cut, look and adjust within limits;
  - `swap_shot`: picks an unused, long-enough, tag-matching shot, never the same file next door, fails cleanly when none is left and on visualizer clips;
  - "all" expands to every clip;
  - a bad op fails alone;
  - Gemini fails twice → friendly reply, no ops, nothing saved;
  - `restore` writes a new version equal to the old one;
  - a debug file per call;
  - the 409s.
- **TS:** `ChatPanel` sends the target and `at`, shows chips and failures, Undo calls restore once.

## Docs to update

- `docs/product.md`: Results screen, add the chat.
- `docs/editor.md`: one line saying the chat edits use the same edit functions.
- `docs/planner-spec.md`: add the chat prompt section (what it gets, what it must do).

## Left to the builder

- Exact prompt wording, and how many turns of history to send (around 10).
- How the "all" render load is handled (parallel or queued), after checking the render service.
- The default `count` for "more of" swaps if a third feels too strong on real clips.
