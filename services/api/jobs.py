"""In-memory job store. One job runs at a time. A finished job is also snapshotted to out/<job>/job.pkl
(see save), so it comes back after an API restart: the demo tabs never show "Job not found"."""

import json
import pickle
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from models import (
    Adjustment,
    CaptionStyle,
    ClipView,
    JobStatus,
    JobView,
    LogLine,
    LookId,
    Moment,
    ShotView,
    SongView,
    StepKey,
    StepState,
    StepView,
)

STEPS: list[tuple[StepKey, str]] = [
    ("trends", "Benchmarking TikTok"),
    ("song", "Analysing song"),
    ("lyrics", "Timing lyrics"),
    ("footage", "Watching footage"),
    ("plan", "Planning clips"),
    ("render", "Rendering"),
    ("judge", "Judging"),
]


@dataclass
class Job:
    id: str
    clip_length: int
    caption_style: CaptionStyle
    status: JobStatus = "analysing"
    error: str | None = None
    steps: list[StepView] = field(default_factory=lambda: [StepView(key=k, label=l) for k, l in STEPS])
    log: list[LogLine] = field(default_factory=list)
    song: SongView | None = None
    shots: list[ShotView] = field(default_factory=list)
    moments: list[Moment] = field(default_factory=list)
    clips: dict[str, ClipView] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)   # display order of clip ids
    sorted: bool = False
    looks: dict[LookId, Adjustment] = field(default_factory=dict)
    started_at: float = field(default_factory=time.monotonic)
    # music visualizer (no footage): styles the drafts take turns through ([] = one per draft: A, B, C, D) and
    # where the lyric symbol goes (None = by aspect ratio)
    visual_styles: list[str] = field(default_factory=list)
    symbol_placement: str | None = None
    benchmark_id: str | None = None   # a TikTok benchmark scan (benchmark.py), optional


_jobs: dict[str, Job] = {}


def reset() -> None:
    _jobs.clear()


def create_job(*, clip_length: int, caption_style: CaptionStyle, job_id: str | None = None,
               visual_styles: list[str] | None = None, symbol_placement: str | None = None,
               benchmark_id: str | None = None) -> Job:
    job = Job(id=job_id or uuid.uuid4().hex[:8], clip_length=clip_length, caption_style=caption_style,
              visual_styles=list(visual_styles or []), symbol_placement=symbol_placement,
              benchmark_id=benchmark_id)
    _jobs[job.id] = job
    return job


def get(job_id: str) -> Job | None:
    job = _jobs.get(job_id)
    if job is None:
        job = _restore(job_id)
    return job


def _snapshot(job_id: str):
    import config
    return config.OUT / job_id / "job.pkl"


def save(job: Job) -> None:
    """Snapshot a finished job next to its files, so it survives an API restart."""
    p = _snapshot(job.id)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes(pickle.dumps(job))
    tmp.replace(p)


def _with_edit_state(clip: ClipView, project: Path) -> ClipView:
    edited, version = False, 0
    try:
        p = json.loads(project.read_text(encoding="utf-8"))
        edited, version = p.get("meta", {}).get("edited_by") == "human", int(p.get("version", 0))
    except (OSError, ValueError):
        pass
    return ClipView(**{**clip.__dict__, "edited": edited, "version": version})


def _restore(job_id: str) -> Job | None:
    if not job_id.isalnum():
        return None
    p = _snapshot(job_id)
    if not p.is_file():
        return None
    try:
        job: Job = pickle.loads(p.read_bytes())
    except Exception:  # noqa: BLE001 - a broken snapshot is just a missing job
        return None
    import config
    # monotonic time restarts in every process: carry on from the last log line, never jump back
    job.started_at = time.monotonic() - (job.log[-1].t if job.log else 0)
    for cid, clip in list(job.clips.items()):
        if "edited" not in clip.__dict__:  # pickled by an API version without these fields
            job.clips[cid] = clip = _with_edit_state(clip, config.OUT / job_id / cid / "project.json")
    for cid, clip in job.clips.items():  # a render the restart interrupted
        if clip.status in ("updating", "rendering", "planned"):
            clip.status = "ready" if (config.OUT / job_id / cid / "clip.mp4").is_file() else "failed"
    _jobs[job.id] = job
    return job


def running() -> Job | None:
    return next((j for j in _jobs.values() if j.status not in ("done", "failed")), None)


def log(job: Job, msg: str) -> None:
    job.log.append(LogLine(t=round(time.monotonic() - job.started_at, 1), msg=msg))


def set_step(job: Job, key: StepKey, state: StepState) -> None:
    for s in job.steps:
        if s.key == key:
            s.state = state


def add_clip(job: Job, clip: ClipView, after: str | None = None) -> None:
    """Add a clip card; variants go right after their original."""
    job.clips[clip.clip_id] = clip
    if after and after in job.order:
        job.order.insert(job.order.index(after) + 1, clip.clip_id)
    else:
        job.order.append(clip.clip_id)


def view(job: Job) -> JobView:
    import benchmark
    bid = getattr(job, "benchmark_id", None)  # jobs pickled before the benchmark existed have none
    return JobView(
        id=job.id, status=job.status, error=job.error, steps=job.steps, log=job.log, song=job.song,
        shots=job.shots, moments=job.moments, clips=[job.clips[c] for c in job.order],
        sorted=job.sorted, caption_style=job.caption_style, looks=job.looks,
        benchmark=benchmark.get(bid) if bid else None,
    )
