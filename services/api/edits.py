"""Editor server side: save (validate + version + re-render), the rebuild actions (move moment, length, style,
reset) and "Make another version". Rebuilds reuse the job's cached analysis in out/<job>/analysis/.

Lane B's builder, validator, renderer and pack assignment come in through an `EditServices`-like object
(`real_services()` by default), so tests run everything with fakes."""

import json
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import config
import jobs
from models import (ClipPlan, ClipView, Moment, PackId, PlanSet, Project, Shot, SongAnalysis, Style, WordTiming)

STYLES: tuple[Style, ...] = ("calm", "normal", "hype")
PACK_IDS: tuple[PackId, ...] = ("punch", "flash", "cinematic", "minimal")


class EditError(ValueError):
    """A bad action value (the API answers 422)."""


@dataclass
class EditServices:
    build_project: Callable[..., Project]
    validate_project: Callable[..., Project]
    render_clip: Callable[[Project, Path], Path]
    assign_pack: Callable[[int], tuple[str, str]]


def real_services() -> EditServices:
    import packs
    import project
    import render

    return EditServices(build_project=project.build_project, validate_project=project.validate_project,
                        render_clip=render.render_clip, assign_pack=packs.assign)


# ---------- files ----------

def clip_dir(job_id: str, clip_id: str) -> Path:
    return config.OUT / job_id / clip_id


def load_project(job_id: str, clip_id: str) -> Project:
    path = clip_dir(job_id, clip_id) / "project.json"
    if not path.is_file():
        raise FileNotFoundError(f"No project for clip {clip_id}")
    return Project.model_validate_json(path.read_text(encoding="utf-8"))


def _latest_version(cdir: Path) -> int:
    versions = [int(p.stem.split(".v")[1]) for p in cdir.glob("project.v*.json") if p.stem.split(".v")[1].isdigit()]
    return max(versions, default=0)


def _write(cdir: Path, p: Project) -> None:
    cdir.mkdir(parents=True, exist_ok=True)
    text = p.model_dump_json(indent=1)
    (cdir / f"project.v{p.version}.json").write_text(text, encoding="utf-8")
    (cdir / "project.json").write_text(text, encoding="utf-8")


# ---------- cached analysis ----------

@dataclass
class Context:
    song: SongAnalysis
    words: list[WordTiming]
    shots: list[Shot]
    moments: list[Moment]
    vocal_peaks: list[float]
    footage_durations: dict[str, float]
    plans: list[ClipPlan] = field(default_factory=list)


def load_context(job_id: str) -> Context:
    an = config.OUT / job_id / "analysis"

    def read(name: str, default: Any) -> Any:
        f = an / f"{name}.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else default

    song = read("song", None)
    if song is None:
        raise FileNotFoundError("This job has no saved analysis")
    plans = read("plans", None)
    return Context(
        song=SongAnalysis.model_validate(song),
        words=[WordTiming.model_validate(w) for w in read("words", [])],
        shots=[Shot.model_validate(s) for s in read("shots", [])],
        moments=[Moment.model_validate(m) for m in read("moments", [])],
        vocal_peaks=list(read("vocal_peaks", [])),
        footage_durations=dict(read("footage_durations", {})),
        plans=PlanSet.model_validate(plans).clips if plans else [],
    )


def _plan_index(clip_id: str) -> int:
    base = clip_id.split("-v")[0]
    try:
        return int(base.lstrip("c")) - 1
    except ValueError:
        return 0


def _prefer_tags(ctx: Context, clip_id: str) -> list[str]:
    i = _plan_index(clip_id)
    return ctx.plans[i].prefer_tags if 0 <= i < len(ctx.plans) else []


# ---------- rebuild actions (return a new, unsaved Project) ----------

def _rebuild(s: Any, ctx: Context, p: Project, *, start: float | None = None, length: float | None = None,
             style: Style | None = None, part: str | None = None, pack: PackId | None = None) -> Project:
    plan = ClipPlan(why="editor", part=part or p.part, start=p.song_start if start is None else start,
                    length=p.length if length is None else length, style=style or p.style,
                    prefer_tags=_prefer_tags(ctx, p.clip_id), reason=p.meta.reason,
                    tiktok_caption=p.meta.tiktok_caption)
    new = s.build_project(job_id=p.job_id, clip_id=p.clip_id, plan=plan, song=ctx.song, words=ctx.words,
                          shots=ctx.shots, footage_durations=ctx.footage_durations, vocal_peaks=ctx.vocal_peaks,
                          caption_style=p.caption_style, pack=pack or p.pack, look=p.look, seed=p.seed,
                          ai_pick=p.meta.ai_pick)
    # Keep what the user chose that a rebuild doesn't decide: grade, effect switches, fades, crops, card info.
    new.version = p.version
    new.caption_style = p.caption_style.model_copy()
    new.adjustment = p.adjustment.model_copy()
    new.effects_enabled = dict(p.effects_enabled)
    new.audio.fade_in, new.audio.fade_out = p.audio.fade_in, p.audio.fade_out
    crops = {sh.shot_ref: (sh.crop_x, sh.crop_y) for sh in p.shots}
    for sh in new.shots:
        if sh.shot_ref in crops:
            sh.crop_x, sh.crop_y = crops[sh.shot_ref]
    new.meta = p.meta.model_copy()
    return s.validate_project(new, ctx.song)


def move_moment(s: Any, ctx: Context, p: Project, start: float) -> Project:
    if not ctx.moments:
        raise EditError("This song has no other moments")
    m = min(ctx.moments, key=lambda m: abs(m.start - start))
    return _rebuild(s, ctx, p, start=m.start, part=m.part)


def set_length(s: Any, ctx: Context, p: Project, length: float) -> Project:
    lo, hi = config.LIMITS["ai_length"] if p.meta.ai_pick else config.LIMITS["user_length"]
    return _rebuild(s, ctx, p, length=float(min(hi, max(lo, length))))


def set_style(s: Any, ctx: Context, p: Project, style: str) -> Project:
    if style not in STYLES:
        raise EditError(f"Unknown style {style!r}; use calm, normal or hype")
    return _rebuild(s, ctx, p, style=style)  # type: ignore[arg-type]


def set_pack(s: Any, ctx: Context, p: Project, pack: str) -> Project:
    """Another effect pack: transitions and effects follow it; the colour look stays (it has its own control)."""
    if pack not in PACK_IDS:
        raise EditError(f"Unknown pack {pack!r}; use punch, flash, cinematic or minimal")
    return _rebuild(s, ctx, p, pack=pack)  # type: ignore[arg-type]


def restore(job_id: str, clip_id: str, version: Any) -> Project:
    """The content of project.v<version>.json, numbered as the current version (Save/undo puts it on top)."""
    try:
        n = int(version)
    except (TypeError, ValueError):
        raise EditError("restore needs a version number") from None
    path = clip_dir(job_id, clip_id) / f"project.v{n}.json"
    if n < 0 or not path.is_file():
        raise FileNotFoundError(f"Clip {clip_id} has no version {n}")
    old = Project.model_validate_json(path.read_text(encoding="utf-8"))
    old.version = load_project(job_id, clip_id).version
    return old


def reset(job_id: str, clip_id: str) -> Project:
    """The AI's original (v0), numbered as the current version so the next Save goes on top."""
    cdir = clip_dir(job_id, clip_id)
    v0 = Project.model_validate_json((cdir / "project.v0.json").read_text(encoding="utf-8"))
    v0.version = load_project(job_id, clip_id).version
    return v0


def run_action(s: Any, job_id: str, clip_id: str, name: str, value: Any) -> Project:
    p = load_project(job_id, clip_id)
    if name == "reset":
        return reset(job_id, clip_id)
    ctx = load_context(job_id)
    if name in ("move_moment", "set_length"):
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise EditError(f"{name} needs a number of seconds") from None
        return move_moment(s, ctx, p, number) if name == "move_moment" else set_length(s, ctx, p, number)
    if name == "set_style":
        return set_style(s, ctx, p, str(value))
    if name == "set_pack":
        return set_pack(s, ctx, p, str(value))
    raise KeyError(name)


# ---------- background renders: one at a time per clip, newest save wins ----------

class _Renderer:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        # one re-render at a time: the render service queues anyway, and a request waiting in its queue counts
        # against render.TIMEOUT (a chat edit on all clips would otherwise time out the last ones)
        self._slot = threading.Lock()
        self._state: dict[tuple[str, str], dict] = {}
        self._threads: list[threading.Thread] = []

    def submit(self, s: Any, job: jobs.Job, clip_id: str, p: Project) -> None:
        key = (job.id, clip_id)
        with self._lock:
            st = self._state.setdefault(key, {"running": False, "pending": None})
            if st["running"]:
                st["pending"] = p  # replaces any older waiting version
                return
            st["running"] = True
            t = threading.Thread(target=self._loop, args=(s, job, clip_id, p, key), daemon=True)
            self._threads.append(t)
        t.start()

    def _loop(self, s: Any, job: jobs.Job, clip_id: str, p: Project, key: tuple[str, str]) -> None:
        while True:
            clip = job.clips.get(clip_id)
            try:
                with self._slot:
                    s.render_clip(p, clip_dir(job.id, clip_id) / "clip.mp4")
                if clip:
                    clip.video_url = f"{config.API_BASE}/files/{job.id}/{clip_id}/clip.mp4?v={p.version}"
                    clip.length = p.length
                    clip.part = p.part
                    clip.status = "ready"
            except Exception as e:  # keep the old MP4; tell the user
                if clip:
                    clip.status = "failed"
                jobs.log(job, f"Re-render of {clip_id} failed: {e}")
            with self._lock:
                st = self._state[key]
                if st["pending"] is not None:
                    p, st["pending"] = st["pending"], None
                    if clip:
                        clip.status = "updating"
                    continue
                st["running"] = False
                return

    def wait_idle(self, timeout: float = 10) -> None:
        for t in list(self._threads):
            t.join(timeout)
        self._threads = [t for t in self._threads if t.is_alive()]


RENDERER = _Renderer()


def wait_idle(timeout: float = 10) -> None:
    """Block until background renders finish (tests, shutdown)."""
    RENDERER.wait_idle(timeout)


# ---------- save ----------

def save(s: Any, job: jobs.Job, clip_id: str, p: Project) -> Project:
    """Validate, write project.v<N+1>.json + project.json (v0 untouched), mark the card updating, re-render."""
    cdir = clip_dir(job.id, clip_id)
    ctx_song = None
    try:
        ctx_song = load_context(job.id).song
    except FileNotFoundError:
        pass
    p = s.validate_project(p, ctx_song)
    p.version = max(_latest_version(cdir), p.version) + 1
    p.meta.edited_by = "human"
    _write(cdir, p)
    clip = job.clips.get(clip_id)
    if clip:
        clip.status = "updating"
        clip.edited = True
        clip.version = p.version
    RENDERER.submit(s, job, clip_id, p)
    return p


# ---------- make another version ----------

def make_variant(s: Any, job: jobs.Job, clip_id: str) -> str:
    """A code-only variation: another moment (another part if there is one), the next pack/look, a new seed.
    Not judged; its card sits right after the original (and its earlier variants)."""
    original = load_project(job.id, clip_id)
    ctx = load_context(job.id)
    siblings = [c for c in job.order if c.startswith(f"{clip_id}-v")]
    n = len(siblings) + 1
    vid = f"{clip_id}-v{n}"

    others = [m for m in ctx.moments if abs(m.start - original.song_start) > 0.05]
    other_parts = [m for m in others if m.part != original.part]
    pool = sorted(other_parts or others, key=lambda m: -m.energy)
    moment = pool[(n - 1) % len(pool)] if pool else None

    base = _plan_index(clip_id)
    pack, look = original.pack, original.look
    for k in range(1, 5):
        pack, look = s.assign_pack(base + n * k)
        if (pack, look) != (original.pack, original.look):
            break

    plan = ClipPlan(why="variant", part=moment.part if moment else original.part,
                    start=moment.start if moment else original.song_start, length=original.length,
                    style=original.style, prefer_tags=_prefer_tags(ctx, clip_id), reason=original.meta.reason,
                    tiktok_caption=original.meta.tiktok_caption)
    p = s.build_project(job_id=job.id, clip_id=vid, plan=plan, song=ctx.song, words=ctx.words, shots=ctx.shots,
                        footage_durations=ctx.footage_durations, vocal_peaks=ctx.vocal_peaks,
                        caption_style=job.caption_style, pack=pack, look=look, seed=original.seed + 100 * n,
                        ai_pick=False)
    p.version = 0
    p.meta.variant_of = clip_id
    p.meta.score = None
    p.meta.ai_pick = False
    p.meta.edited_by = "ai"
    p = s.validate_project(p, ctx.song)
    _write(clip_dir(job.id, vid), p)

    jobs.add_clip(job, ClipView(clip_id=vid, status="rendering", part=p.part, length=p.length, ai_pick=False,
                                reason=p.meta.reason, tiktok_caption=p.meta.tiktok_caption, variant_of=clip_id,
                                width=p.width, height=p.height),
                  after=siblings[-1] if siblings else clip_id)
    jobs.log(job, f"Making another version of {clip_id}: {p.part.replace('_', ' + ')} at "
                  f"{int(p.song_start // 60)}:{int(p.song_start % 60):02d}, {pack} pack")
    RENDERER.submit(s, job, vid, p)
    return vid
