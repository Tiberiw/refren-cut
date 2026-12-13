"""Apply the chat's ops to one clip's project. The LLM only names edits; code here does them, with the same rebuild
actions as the editor and every value clamped to shared/limits.json. One bad op never blocks the others.
(edits.save runs validate_project afterwards, so cuts stay on beats.)"""

from typing import Any, get_args

import config
import edits
from models import Adjustment, CaptionStyle, ChatOp, EffectType, Project, Shot, ShotPlacement
from packs import LOOKS

REBUILD_OPS = ("move_moment", "set_length", "set_style", "set_pack")
SHOT_OPS = ("set_transition", "swap_shot")
TRANSITIONS = ("none", "flash", "whip", "zoom")
BAD_TAGS = {"dark", "blurry"}
EPS = 1e-6


class OpError(ValueError):
    """The op can't be done on this clip; the reason is shown to the user."""


def fmt_t(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def _num(value: Any, what: str) -> float:
    try:
        return float(str(value).strip().replace(",", ".").rstrip("s"))
    except (TypeError, ValueError):
        raise OpError(f"{what} needs a number, got {value!r}") from None


def _bool(value: Any) -> bool:
    v = str(value).strip().lower()
    if v in ("true", "on", "yes", "1"):
        return True
    if v in ("false", "off", "no", "0"):
        return False
    raise OpError(f"expected on/off, got {value!r}")


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, v))


def _footage_mode(p: Project) -> None:
    if not p.shots or (p.visual is not None and p.visual.mode == "collage"):
        raise OpError("this clip has no footage cuts")


def _base_ref(ref: str) -> str:
    return ref.split("~")[0]


def normalise_ro(text: str) -> str:
    return text.translate(str.maketrans("şţŞŢ", "șțȘȚ"))


# ---------- shot swap ----------

def _pick(ctx: edits.Context, p: Project, i: int, used: set[str], tags: list[str], avoid: list[str]) -> Shot | None:
    slot = p.shots[i]
    near = {p.shots[j].footage for j in (i - 1, i + 1) if 0 <= j < len(p.shots)}
    need = slot.length * slot.speed - EPS
    ok = [s for s in ctx.shots
          if s.id not in used and s.end - s.start >= need and f"proxies/{s.footage}" not in near
          and not (set(s.tags) & BAD_TAGS - set(tags)) and not (set(s.tags) & set(avoid))]
    if tags:
        full = [s for s in ok if set(tags) <= set(s.tags)]
        ok = full or [s for s in ok if set(tags) & set(s.tags)]
    in_clip = {pl.footage for pl in p.shots}  # a file the clip doesn't show yet first (editing-rules: Footage)
    return max(ok, key=lambda s: (f"proxies/{s.footage}" not in in_clip, s.score), default=None)


def swap_shots(p: Project, ctx: edits.Context, *, at: float | None, tags: list[str], avoid_tags: list[str],
               count: int | None) -> list[str]:
    """Replace shots in place (slot time, length, speed and transition kept). Returns one label per swap."""
    _footage_mode(p)
    by_id = {s.id: s for s in ctx.shots}

    def shot_of(pl: ShotPlacement) -> Shot | None:
        return by_id.get(_base_ref(pl.shot_ref))

    n = len(p.shots)
    if at is not None:
        t = _clamp(at, 0.0, p.length - EPS)
        targets = [next((i for i, s in enumerate(p.shots) if s.clip_t <= t < s.clip_t + s.length + EPS), n - 1)]
    elif avoid_tags:
        targets = [i for i, pl in enumerate(p.shots) if set(getattr(shot_of(pl), "tags", [])) & set(avoid_tags)]
        if not targets:
            raise OpError(f"no {'/'.join(avoid_tags)} shots in this clip")
        targets = targets[:count] if count else targets
    elif tags:
        k = max(1, n // 3) if count is None else max(1, count)
        pool = [i for i, pl in enumerate(p.shots)
                if not set(getattr(shot_of(pl), "tags", [])) & set(tags) and (i > 0 or k >= n)]
        targets = sorted(pool, key=lambda i: getattr(shot_of(p.shots[i]), "score", 0.0))[:k]
        if not targets:
            raise OpError(f"every shot is already {'/'.join(tags)}")
    else:
        raise OpError("say which shot (a time) or which kind of shots")

    used = {_base_ref(s.shot_ref) for s in p.shots}
    labels: list[str] = []
    for i in sorted(targets):
        shot = _pick(ctx, p, i, used, tags, avoid_tags)
        if shot is None:
            continue
        old = p.shots[i]
        used.add(shot.id)
        p.shots[i] = old.model_copy(update=dict(
            shot_ref=shot.id, footage=f"proxies/{shot.footage}", footage_start=shot.start,
            footage_duration=ctx.footage_durations.get(shot.footage, shot.end),
            crop_x=_clamp(shot.subject_x, 0.0, 1.0), crop_y=0.5, frame_blend=old.speed < 1.0))
        kind = "/".join(t for t in shot.tags if t not in BAD_TAGS)
        labels.append(f"swap at {fmt_t(old.clip_t)} → {(kind + ' shot') if kind else 'shot'} from {shot.footage}")
    if not labels:
        wanted = "/".join(tags) if tags else "usable"
        raise OpError(f"no unused {wanted} shots left that fit")
    return labels


# ---------- one op ----------

def _rebuild_op(s: Any, ctx: edits.Context, p: Project, o: ChatOp) -> tuple[Project, str]:
    if o.op == "move_moment":
        new = edits.move_moment(s, ctx, p, _num(o.value, "move_moment"))
        return new, f"moment → {new.part.replace('_', ' + ')} at {fmt_t(new.song_start)}"
    if o.op == "set_length":
        new = edits.set_length(s, ctx, p, _num(o.value, "set_length"))
        return new, f"length → {round(new.length)} s"
    if o.op == "set_style":
        return edits.set_style(s, ctx, p, str(o.value)), f"style → {o.value}"
    return edits.set_pack(s, ctx, p, str(o.value)), f"pack → {o.value}"


def _edit_op(ctx: edits.Context, p: Project, o: ChatOp) -> list[str]:
    """Change p in place; return labels."""
    lim = config.LIMITS
    if o.op == "set_look":
        if o.value not in LOOKS:
            raise OpError(f"unknown look {o.value!r}; use {', '.join(LOOKS)}")
        p.look = o.value  # type: ignore[assignment]
        p.adjustment = LOOKS[o.value].model_copy()  # type: ignore[index]
        return [f"look → {o.value}"]
    if o.op == "adjust":
        if o.key not in Adjustment.model_fields:
            raise OpError(f"unknown setting {o.key!r}")
        lo, hi = lim["adjustment"][o.key]
        v = round(_clamp(getattr(p.adjustment, o.key) + _num(o.value, o.key), lo, hi), 3)
        setattr(p.adjustment, o.key, v)
        return [f"{o.key} → {v:+.2f}"]
    if o.op == "toggle_effect":
        if o.key not in get_args(EffectType):
            raise OpError(f"unknown effect {o.key!r}")
        on = _bool(o.value)
        p.effects_enabled[o.key] = on  # type: ignore[index]
        return [f"{o.key.replace('_', ' ')} {'on' if on else 'off'}"]
    if o.op == "set_fade":
        if o.key not in ("in", "out"):
            raise OpError("fade is 'in' or 'out'")
        lo, hi = lim[f"fade_{o.key}"]
        v = round(_clamp(_num(o.value, "fade"), lo, hi), 2)
        setattr(p.audio, f"fade_{o.key}", v)
        return [f"fade {o.key} → {v:g} s"]
    if o.op == "set_transition":
        _footage_mode(p)
        if o.value not in TRANSITIONS:
            raise OpError(f"unknown transition {o.value!r}; use none, flash, whip or zoom")
        if len(p.shots) < 2:
            raise OpError("this clip has no cuts")
        if o.at is None:
            for s in p.shots[1:]:
                s.transition_in = o.value  # type: ignore[assignment]
            return [f"every cut → {o.value}"]
        s = min(p.shots[1:], key=lambda s: abs(s.clip_t - o.at))
        s.transition_in = o.value  # type: ignore[assignment]
        return [f"cut at {fmt_t(s.clip_t)} → {o.value}"]
    if o.op == "swap_shot":
        return swap_shots(p, ctx, at=o.at, tags=o.tags, avoid_tags=o.avoid_tags, count=o.count)
    if o.op == "set_caption_style":
        if o.key not in ("font", "highlight", "text", "outline"):
            raise OpError(f"unknown caption setting {o.key!r}")
        value = str(o.value or "").strip()
        if o.key != "font":
            value = value.upper()
        try:
            p.caption_style = CaptionStyle.model_validate({**p.caption_style.model_dump(), o.key: value})
        except ValueError:
            raise OpError(f"{value!r} is not a valid caption {o.key}") from None
        return [f"caption {o.key} → {value}"]
    if o.op == "set_tiktok_caption":
        text = normalise_ro(str(o.value or "")).strip()[:300]
        if not text:
            raise OpError("the caption is empty")
        p.meta.tiktok_caption = text
        return ["TikTok caption updated"]
    raise OpError(f"{o.op} can't be applied to a clip here")


# ---------- all ops for one clip ----------

def apply_ops(s: Any, ctx: edits.Context, p: Project, ops: list[ChatOp]) -> tuple[Project, list[str], list[str]]:
    """Rebuild ops first (they replace the shots), then the rest in order. Returns (project, applied, failed)."""
    applied: list[str] = []
    failed: list[str] = []
    rebuilt = False
    for o in [o for o in ops if o.op in REBUILD_OPS] + [o for o in ops if o.op not in REBUILD_OPS]:
        try:
            if o.op in REBUILD_OPS:
                p, label = _rebuild_op(s, ctx, p, o)
                applied.append(label)
                rebuilt = True
            else:
                work = p.model_copy(deep=True)
                labels = _edit_op(ctx, work, o)
                p = work
                suffix = " (after rebuild)" if rebuilt and o.op in SHOT_OPS else ""
                applied.extend(label + suffix for label in labels)
        except (OpError, edits.EditError) as e:
            failed.append(f"{o.op}: {e}")
    return p, applied, failed
