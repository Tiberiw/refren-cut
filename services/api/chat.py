"""Clip chat on the Results screen: the author asks for changes in plain words, Gemini answers with ops
(prompts/chat.md), chat_ops applies them and edits.save writes a new version of each changed clip and re-renders it.
The browser keeps the conversation; every prompt and answer is saved in out/<job>/debug/chat-<n>.*"""

import threading
from collections import Counter
from typing import Any

import config
import edits
import jobs
from chat_ops import apply_ops, fmt_t
from llm import Llm, LlmError, load_prompt
from models import ChatAnswer, ChatClipResult, ChatOp, ChatRequest, ChatResponse, Project

HISTORY_TURNS = 10
FAILED_REPLY = "Sorry, I couldn't work that out. Try rephrasing it, or open the clip in Edit."

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


class ChatBusy(RuntimeError):
    pass


def lock_for(job_id: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(job_id, threading.Lock())


# ---------- who is who ----------

def labels(job: jobs.Job) -> dict[str, str]:
    """Clip id → how the user sees it: "#1" by rank (score order once sorted), variants "#1 v1"."""
    originals = [c for c in job.order if not job.clips[c].variant_of]
    if job.sorted:
        originals.sort(key=lambda c: -(job.clips[c].score if job.clips[c].score is not None else -1e9))
    out = {c: f"#{i + 1}" for i, c in enumerate(originals)}
    for c in job.order:
        v = job.clips[c].variant_of
        if v:
            out[c] = f"{out.get(v, '#?')} v{c.rsplit('-v', 1)[-1]}"
    return out


def has_project(job: jobs.Job, cid: str) -> bool:
    """A clip whose build failed has no project.json: the chat leaves it out instead of failing."""
    return (edits.clip_dir(job.id, cid) / "project.json").is_file()


def target_clips(job: jobs.Job, target: str) -> list[str]:
    if target == "all":
        return [c for c in job.order if not job.clips[c].variant_of and has_project(job, c)]
    return [target]


# ---------- prompt ----------

def _fmt_clip(label: str, cid: str, job: jobs.Job, p: Project, ctx: edits.Context) -> str:
    view = job.clips[cid]
    shots = {s.id: s for s in ctx.shots}
    kind = "TikTok trend version" if view.trend else ("the AI's pick" if p.meta.ai_pick else "")
    effects = ", ".join(f"{k} {'on' if v else 'off'}" for k, v in p.effects_enabled.items())
    cs = p.caption_style
    head = (f"### {label} = {cid}{' (' + kind + ')' if kind else ''}"
            f"{'' if view.score is None else f' · score {view.score:.1f}'}\n"
            f"part {p.part.replace('_', ' + ')} · start {p.song_start:.2f}s · length {p.length:.1f}s · "
            f"style {p.style} · pack {p.pack} · look {p.look} · fade in {p.audio.fade_in:g}s / out {p.audio.fade_out:g}s\n"
            f"effects: {effects}\n"
            f"captions: {cs.font}, highlight {cs.highlight}, text {cs.text}, outline {cs.outline}\n"
            f"TikTok caption: {p.meta.tiktok_caption}\n")
    if not p.shots:
        return head + "no footage cuts (music visualizer)\n"
    if p.visual is not None and p.visual.mode == "collage":
        head += "slow collage: shot swaps and transitions don't apply\n"
    lines = []
    for i, s in enumerate(p.shots):
        sh = shots.get(s.shot_ref.split("~")[0])
        tags = f" [{', '.join(sh.tags)}]" if sh and sh.tags else ""
        score = f" score {sh.score:.2f}" if sh else ""
        cut = "" if i == 0 else f" · transition {s.transition_in}"
        lines.append(f"  shot {i + 1}: {fmt_t(s.clip_t)}–{fmt_t(s.clip_t + s.length)} "
                     f"{s.footage.removeprefix('proxies/')}{tags}{score}{cut}")
    return head + "shots:\n" + "\n".join(lines) + "\n"


def _fmt_tags(ctx: edits.Context) -> str:
    counts = Counter(t for s in ctx.shots for t in s.tags)
    if not counts:
        return "No tagged footage."
    return ", ".join(f"{t} ×{n}" for t, n in counts.most_common())


def build_prompt(job: jobs.Job, req: ChatRequest, clips: list[str], names: dict[str, str],
                 ctx: edits.Context, projects: dict[str, Project]) -> str:
    lim = config.LIMITS
    clip_text = "\n".join(_fmt_clip(names[c], c, job, projects[c], ctx) for c in job.order if c in projects)
    moments = "\n".join(f'{m.start:.2f}s | {m.part} | "{m.lyric}" | energy {m.energy:.2f}'
                        for m in ctx.moments) or "No other moments."
    target = "all clips: " + ", ".join(f"{names[c]} = {c}" for c in clips) if req.target == "all" \
        else f"{names[req.target]} = {req.target} only"
    at = (f"Clip {names[clips[0]]} is paused at {fmt_t(req.at)}: \"here\", \"this shot\" or \"this cut\" mean "
          f"that time." if req.at is not None and req.target != "all"
          else "No clip is paused at a specific time.")
    history = "\n".join(f"{t.role}: {t.text}" for t in req.history[-HISTORY_TURNS:]) or "(none)"
    adjust = ", ".join(f"{k} {lo:g}…{hi:g}" for k, (lo, hi) in lim["adjustment"].items())
    rules = (config.ROOT / "docs" / "editing-rules.md").read_text(encoding="utf-8")
    return load_prompt(
        "chat", clips=clip_text, moments=moments, shots=_fmt_tags(ctx), target=target, at=at, history=history,
        message=req.message, rules=rules, fonts=", ".join(config.FONT_POOL), adjust_ranges=adjust,
        user_length="{}–{}".format(*lim["user_length"]), ai_length="{}–{}".format(*lim["ai_length"]),
        fade_in_max=lim["fade_in"][1], fade_out_max=lim["fade_out"][1])


def _debug_tag(job_id: str) -> str:
    debug = config.OUT / job_id / "debug"
    n = len(list(debug.glob("chat-*.prompt.md"))) if debug.is_dir() else 0
    return f"chat-{n + 1}"


# ---------- run ----------

def run_chat(llm: Llm, s: Any, job: jobs.Job, req: ChatRequest) -> ChatResponse:
    lock = lock_for(job.id)
    if not lock.acquire(blocking=False):
        raise ChatBusy("Still working on the last message")
    try:
        return _run(llm, s, job, req)
    finally:
        lock.release()


def _run(llm: Llm, s: Any, job: jobs.Job, req: ChatRequest) -> ChatResponse:
    clips = target_clips(job, req.target)
    names = labels(job)
    ctx = edits.load_context(job.id)
    projects = {c: edits.load_project(job.id, c) for c in job.order if has_project(job, c)}
    prompt = build_prompt(job, req, clips, names, ctx, projects)
    try:
        ans = llm.generate_json(tag=_debug_tag(job.id), prompt=prompt, schema=ChatAnswer,
                                debug_dir=config.OUT / job.id / "debug")
    except LlmError:
        return ChatResponse(reply=FAILED_REPLY)

    per_clip: dict[str, list[ChatOp]] = {}
    for o in ans.ops:
        for cid in (clips if o.clip == "all" else [o.clip]):
            per_clip.setdefault(cid, []).append(o)

    results: list[ChatClipResult] = []
    for cid, ops in per_clip.items():
        if cid not in job.clips:
            results.append(ChatClipResult(clip_id=cid, failed=[f"{o.op}: there is no clip {cid}" for o in ops]))
            continue
        if cid not in clips:
            results.append(ChatClipResult(clip_id=cid, failed=[f"{o.op}: not in this conversation's target"
                                                               for o in ops]))
            continue
        results.append(_apply_to_clip(s, job, ctx, cid, ops, names))
    return ChatResponse(reply=_honest(ans.reply, results), results=results)


def _honest(reply: str, results: list[ChatClipResult]) -> str:
    """The model writes its reply before code applies the ops: never let it claim a change that failed."""
    failed = [f.split(": ", 1)[-1] for r in results for f in r.failed]
    if not failed:
        return reply
    if not any(r.applied for r in results):
        reasons = "; ".join(dict.fromkeys(failed))
        return f"Sorry, I couldn't make that change: {reasons}."
    return f"{reply} (Some of it couldn't be applied: see below.)"


def _apply_to_clip(s: Any, job: jobs.Job, ctx: edits.Context, cid: str, ops: list[ChatOp],
                   names: dict[str, str]) -> ChatClipResult:
    res = ChatClipResult(clip_id=cid)
    edits_ops = [o for o in ops if o.op != "make_variant"]
    if edits_ops:
        before = edits.load_project(job.id, cid)
        p, res.applied, res.failed = apply_ops(s, ctx, before, edits_ops)
        if res.applied:
            saved = edits.save(s, job, cid, p)
            res.previous_version, res.version = before.version, saved.version
            job.clips[cid].tiktok_caption = saved.meta.tiktok_caption
            jobs.log(job, f"Chat changed {names.get(cid, cid)}: {', '.join(res.applied)}")
    if any(o.op == "make_variant" for o in ops):
        try:
            vid = edits.make_variant(s, job, cid)
            res.applied.append(f"new version → {vid}")
        except FileNotFoundError as e:
            res.failed.append(f"make_variant: {e}")
    return res
