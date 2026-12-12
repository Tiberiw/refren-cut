"""In-memory job store. Lost on restart, which is fine for a demo. One job runs at a time."""

import time
import uuid
from dataclasses import dataclass, field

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


_jobs: dict[str, Job] = {}


def reset() -> None:
    _jobs.clear()


def create_job(*, clip_length: int, caption_style: CaptionStyle, job_id: str | None = None) -> Job:
    job = Job(id=job_id or uuid.uuid4().hex[:8], clip_length=clip_length, caption_style=caption_style)
    _jobs[job.id] = job
    return job


def get(job_id: str) -> Job | None:
    return _jobs.get(job_id)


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
    return JobView(
        id=job.id, status=job.status, error=job.error, steps=job.steps, log=job.log, song=job.song,
        shots=job.shots, moments=job.moments, clips=[job.clips[c] for c in job.order],
        sorted=job.sorted, caption_style=job.caption_style, looks=job.looks,
    )
