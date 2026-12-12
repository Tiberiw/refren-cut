"""Planner: Gemini picks 4 clips (part, start, length, style, shots); code makes the answer valid."""

from collections import Counter
from pathlib import Path

import config
from llm import Llm, LlmError, load_prompt
from models import ClipPlan, Moment, Part, PlanSet, Shot, TrendEdit

N_CLIPS = 4
AI_PICK_INDEX = 3
HASHTAGS = "#muzica #fyp #romania #newmusic"


def _fmt_moments(moments: list[Moment]) -> str:
    return "\n".join(f'{m.start:.2f}s | {m.part} | "{m.lyric}" | energy {m.energy:.2f}' for m in moments)


def _fmt_shots(shots: list[Shot]) -> str:
    counts = Counter(t for s in shots for t in s.tags)
    lines = ["Shots per tag: " + (", ".join(f"{t} {n}" for t, n in counts.most_common()) or "no tags")]
    for s in sorted(shots, key=lambda s: -s.score)[:10]:
        lines.append(f"{s.id} | {s.end - s.start:.1f}s | score {s.score:.2f} | {', '.join(s.tags) or '-'}")
    return "\n".join(lines)


def _rules() -> str:
    return (config.ROOT / "docs" / "editing-rules.md").read_text(encoding="utf-8")


def plan_clips(llm: Llm, *, moments: list[Moment], shots: list[Shot], user_length: int,
               debug_dir: Path, trends: str = "No TikTok benchmark for this job.",
               hashtags: list[str] | None = None, trend: TrendEdit | None = None) -> PlanSet:
    """Always returns 4 valid plans (5 with a TikTok trend: clips 4-5 become the trend versions);
    never raises because of the LLM."""
    prompt = load_prompt("planner", moments=_fmt_moments(moments), shots=_fmt_shots(shots),
                         user_length=user_length, ai_min=config.LIMITS["ai_length"][0],
                         ai_max=config.LIMITS["ai_length"][1], max_same_part=config.LIMITS["max_same_part"],
                         rules=_rules(), trends=trends)
    try:
        raw = llm.generate_json(tag="planner", prompt=prompt, schema=PlanSet, debug_dir=debug_dir)
    except LlmError:
        plans = default_plans(moments, user_length, hashtags=hashtags)
    else:
        plans = validate_plans(raw, moments, user_length, hashtags=hashtags)
    return add_trend_versions(plans, moments, trend, hashtags) if trend else plans


TREND_PARTS = ("chorus", "hook", "prechorus_chorus")   # the winners open on the chorus or the hook


def add_trend_versions(plans: PlanSet, moments: list[Moment], trend: TrendEdit,
                       hashtags: list[str] | None = None) -> PlanSet:
    """Clips 1-3 keep our rules. The AI's pick (clip 4) and a new clip 5 become TikTok trend versions: the
    winners' cut pace and length. Clip 5 takes the strongest other chorus/hook moment."""
    note = f" Cut like this week's TikTok winners: a cut every {trend.cut_every_s:.1f} s, {trend.length:.0f} s long."
    c4 = plans.clips[AI_PICK_INDEX]
    first = c4.model_copy(update={"trend": trend, "length": trend.length, "reason": c4.reason.rstrip() + note})
    used = {c.start for c in plans.clips}
    pool = sorted(moments, key=lambda m: -m.energy)
    pick = (next((m for m in pool if m.part in TREND_PARTS and m.start not in used), None)
            or next((m for m in pool if m.start != c4.start), None) or pool[0])
    second = ClipPlan(why="TikTok trend version on another strong moment.", part=pick.part, start=pick.start,
                      length=trend.length, style="normal", prefer_tags=["artist_face", "closeup"],
                      reason=_REASONS[pick.part] + note, tiktok_caption=_caption(pick.lyric, hashtags), trend=trend)
    return PlanSet(clips=plans.clips[:AI_PICK_INDEX] + [first, second])


def _nearest(moments: list[Moment], t: float) -> Moment:
    return min(moments, key=lambda m: abs(m.start - t))


def validate_plans(raw: PlanSet, moments: list[Moment], user_length: int,
                   hashtags: list[str] | None = None) -> PlanSet:
    """Exactly 4 plans; starts snapped to candidates (part taken from the candidate); clips 1–3 at the
    user's length, clip 4 within ai_length; at most max_same_part clips on one part."""
    lo, hi = config.LIMITS["ai_length"]
    clips = list(raw.clips[:N_CLIPS])
    if len(clips) < N_CLIPS:
        clips += default_plans(moments, user_length, hashtags=hashtags).clips[len(clips):]

    fixed: list[ClipPlan] = []
    for i, c in enumerate(clips):
        m = _nearest(moments, c.start)
        length = user_length if i != AI_PICK_INDEX else min(max(c.length, lo), hi)
        # trend is set only by code (add_trend_versions), never taken from the LLM
        fixed.append(c.model_copy(update={"start": m.start, "part": m.part, "length": length, "trend": None}))
    return PlanSet(clips=_rebalance(fixed, moments, hashtags))


def _rebalance(clips: list[ClipPlan], moments: list[Moment], hashtags: list[str] | None = None) -> list[ClipPlan]:
    cap = config.LIMITS["max_same_part"]
    clips = list(clips)
    while True:
        counts = Counter(c.part for c in clips)
        over = next((p for p, n in counts.items() if n > cap), None)
        if over is None:
            return clips
        others = [m for m in moments if m.part != over]
        if not others:
            return clips   # the song only has one kind of moment; nothing to swap to
        unused = [m for m in others if counts[m.part] == 0] or others
        best = max(unused, key=lambda m: (-counts[m.part], m.energy))
        i = max(i for i, c in enumerate(clips) if c.part == over)   # the lowest-ranked one goes
        clips[i] = clips[i].model_copy(update={
            "start": best.start, "part": best.part,
            "why": f"Rebalanced: too many clips on {over}.",
            "tiktok_caption": _caption(best.lyric, hashtags),
        })


def _caption(lyric: str, hashtags: list[str] | None = None) -> str:
    """The lyric plus hashtags: the TikTok benchmark's winners' hashtags when there is one."""
    return f"„{lyric}” {' '.join(hashtags[:4]) if hashtags else HASHTAGS}"


_REASONS: dict[Part, str] = {
    "chorus": "Opens straight on the chorus, the part people remember.",
    "prechorus_chorus": "Builds through the pre-chorus and drops into the chorus.",
    "hook": "Starts right on the hook line for an instant grab.",
    "verse": "A calmer verse moment that shows another side of the song.",
    "bridge": "The bridge gives a fresh moment that differs from the other clips.",
}


def default_plans(moments: list[Moment], user_length: int, hashtags: list[str] | None = None) -> PlanSet:
    """Rule-based plans used when Gemini fails: first chorus (normal), last chorus (hype),
    pre-chorus + chorus (calm), and the most energetic other moment at 30 s as the AI's pick."""
    by_time = sorted(moments, key=lambda m: m.start)
    by_energy = sorted(moments, key=lambda m: -m.energy)
    choruses = [m for m in by_time if m.part == "chorus"] or by_energy
    pre = [m for m in by_time if m.part == "prechorus_chorus"] or by_energy
    picks = [choruses[0], choruses[-1], pre[0]]
    other = [m for m in by_energy if m.part not in {"chorus", "prechorus_chorus"}]
    picks.append(other[0] if other else by_energy[0])
    styles = ["normal", "hype", "calm", "normal"]
    clips = [
        ClipPlan(why="Default plan (Gemini unavailable).", part=m.part, start=m.start,
                 length=user_length if i != AI_PICK_INDEX else 30, style=styles[i],
                 prefer_tags=["artist_face", "closeup"], reason=_REASONS[m.part],
                 tiktok_caption=_caption(m.lyric, hashtags))
        for i, m in enumerate(picks)
    ]
    return PlanSet(clips=_rebalance(clips, moments, hashtags))
