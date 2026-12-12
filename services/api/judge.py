"""Judge: Gemini watches a rendered clip and scores it 0–10 with an English reason. Results sort by score."""

import json
from pathlib import Path

from pydantic import BaseModel

import jobs
from llm import Llm, LlmError, load_prompt


class _Verdict(BaseModel):
    score: float
    reason: str


def judge_clip(llm: Llm, mp4: Path, facts: dict, debug_dir: Path, *, clip_id: str,
               fallback_reason: str, trends: str = "No TikTok benchmark for this job.") -> tuple[float | None, str]:
    """(score 0–10, reason). If Gemini fails: (None, fallback_reason) — the planner's reason."""
    prompt = load_prompt("judge", facts=json.dumps(facts, ensure_ascii=False), trends=trends)
    try:
        v = llm.generate_json(tag=f"judge-{clip_id}", prompt=prompt, schema=_Verdict, files=[mp4],
                              debug_dir=debug_dir)
    except LlmError:
        return None, fallback_reason
    return round(min(max(v.score, 0.0), 10.0), 1), v.reason.strip() or fallback_reason


def sort_clips(job: jobs.Job) -> None:
    """Originals by score (desc, unscored last, stable); each variant right after its original."""
    originals = [c for c in job.order if not job.clips[c].variant_of]
    originals.sort(key=lambda c: (job.clips[c].score is None, -(job.clips[c].score or 0)))
    order: list[str] = []
    for c in originals:
        order.append(c)
        order += [v for v in job.order if job.clips[v].variant_of == c]
    job.order = order
    job.sorted = True
