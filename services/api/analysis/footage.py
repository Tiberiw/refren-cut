"""Footage analysis: Gemini watches each file and lists shots; the ffmpeg motion scan is the fallback.
Long shots are split into <= 4 s chunks so every chunk is a unique footage moment."""

import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from llm import Llm, LlmError, load_prompt
from models import Shot

MIN_SHOT = 0.5          # seconds; shorter shots are dropped
MAX_SHOT = 4.0          # seconds; longer shots are split
BAD_TAGS = {"dark", "blurry"}
BAD_TAG_FACTOR = 0.3
MOTION_JUMP = 0.2       # energy change that starts a new motion shot


class _GeminiShot(BaseModel):
    start: float
    end: float
    score: float
    subject_x: float
    tags: list[str]


class _FootageAnswer(BaseModel):
    shots: list[_GeminiShot]


class _FileShots(BaseModel):
    index: int
    file: str = ""
    shots: list[_GeminiShot]


class _BatchAnswer(BaseModel):
    files: list[_FileShots]


BATCH = 10  # small analysis copies per Gemini request


def _media():
    from analysis import media   # lane B's module, imported lazily
    return media


def split_long(shots: list[Shot], max_len: float = MAX_SHOT) -> list[Shot]:
    """Every shot longer than max_len becomes equal contiguous chunks; ids become <stem>-<n> per file."""
    out: list[Shot] = []
    for s in shots:
        n = max(1, math.ceil((s.end - s.start) / max_len - 1e-9))
        step = (s.end - s.start) / n
        for k in range(n):
            end = s.end if k == n - 1 else s.start + step * (k + 1)
            out.append(s.model_copy(update={"start": s.start + step * k, "end": end}))
    counters: dict[str, int] = {}
    for i, s in enumerate(out):
        stem = Path(s.footage).stem
        counters[stem] = counters.get(stem, 0) + 1
        out[i] = s.model_copy(update={"id": f"{stem}-{counters[stem]}"})
    return out


def motion_shots(file: Path) -> list[Shot]:
    """Shots cut where the motion energy jumps; score = mean energy; no tags, centred subject."""
    energy = _media().motion_scan(file)
    if not energy:
        return []
    shots, start = [], 0
    for i in range(1, len(energy) + 1):
        if i == len(energy) or abs(energy[i] - energy[i - 1]) > MOTION_JUMP:
            seg = energy[start:i]
            shots.append(Shot(id="", footage=file.name, start=float(start), end=float(i),
                              score=round(sum(seg) / len(seg), 3), subject_x=0.5, tags=[]))
            start = i
    return shots


def _gemini_shots(llm: Llm, file: Path, duration: float, debug_dir: Path, upload: Path | None = None) -> list[Shot]:
    prompt = load_prompt("footage", file=file.name, duration=f"{duration:.1f}")
    answer = llm.generate_json(tag=f"footage-{file.stem}", prompt=prompt, schema=_FootageAnswer,
                               files=[upload or file], debug_dir=debug_dir)
    return _clean(answer.shots, file, duration)


def _clean(gshots: list[_GeminiShot], file: Path, duration: float) -> list[Shot]:
    shots = []
    for g in gshots:
        start, end = max(0.0, g.start), min(duration, g.end)
        if end - start < MIN_SHOT:
            continue
        tags = [t.strip().lower() for t in g.tags]
        score = min(max(g.score, 0.0), 1.0) * (BAD_TAG_FACTOR if BAD_TAGS & set(tags) else 1.0)
        shots.append(Shot(id="", footage=file.name, start=start, end=end, score=round(score, 4),
                          subject_x=min(max(g.subject_x, 0.0), 1.0), tags=tags))
    return shots


def analyse_file(llm: Llm, file: Path, debug_dir: Path, upload: Path | None = None) -> tuple[list[Shot], str]:
    """One file's shots (not split yet) and where they came from: "gemini", or "motion" when Gemini
    failed or found nothing (callers don't cache those, so Gemini is asked again next time).
    `upload` is a smaller copy with the same timeline (media.analysis_copy) sent to Gemini instead of `file`;
    names, times and the motion fallback always follow `file`."""
    try:
        shots = _gemini_shots(llm, file, _media().probe_duration(file), debug_dir, upload)
    except LlmError:
        shots = []
    if shots:
        return sorted(shots, key=lambda s: s.start), "gemini"
    return sorted(motion_shots(file), key=lambda s: s.start), "motion"


def _one_file(llm: Llm, file: Path, debug_dir: Path) -> list[Shot]:
    return analyse_file(llm, file, debug_dir)[0]


def analyse_footage(llm: Llm, files: list[Path], debug_dir: Path, workers: int = 1) -> list[Shot]:
    """Shots of all files (proxies), split to <= 4 s, with unique ids. Gemini failure for a file
    falls back to that file's motion scan."""
    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            per_file = list(pool.map(lambda f: _one_file(llm, f, debug_dir), files))
    else:
        per_file = [_one_file(llm, f, debug_dir) for f in files]
    return split_long([s for shots in per_file for s in shots])


def analyse_batch(llm: Llm, items: list[tuple[Path, Path | None]], debug_dir: Path) -> list[tuple[list[Shot], str]]:
    """Several files in ONE Gemini request (each as its small `upload` copy when given). Returns, per file in order,
    its shots (not split yet) and "gemini" — or that file's motion scan and "motion" when the request failed or
    the answer left the file out (callers don't cache those)."""
    durations = [_media().probe_duration(f) for f, _ in items]
    listing = "\n".join(f"{i + 1}. {f.name} ({d:.1f} s)" for i, ((f, _), d) in enumerate(zip(items, durations)))
    try:
        answer = llm.generate_json(tag=f"footage-batch-{items[0][0].stem}",
                                   prompt=load_prompt("footage_batch", files=listing, count=str(len(items))),
                                   schema=_BatchAnswer, files=[u or f for f, u in items], debug_dir=debug_dir)
        by_index = {fs.index: fs for fs in answer.files}
        by_name = {fs.file: fs for fs in answer.files}
    except LlmError:
        by_index, by_name = {}, {}
    out = []
    for i, ((f, _), d) in enumerate(zip(items, durations)):
        fs = by_index.get(i + 1)
        if fs is None or (fs.file and fs.file != f.name and f.name in by_name):
            fs = by_name.get(f.name, fs)
        shots = _clean(fs.shots, f, d) if fs else []
        if shots:
            out.append((sorted(shots, key=lambda s: s.start), "gemini"))
        else:
            out.append((sorted(motion_shots(f), key=lambda s: s.start), "motion"))
    return out
