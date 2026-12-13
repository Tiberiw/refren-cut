"""Runs one job end to end: prepare → analyse (parallel) → plan → build + render + judge each clip → sort.
Every external piece is a callable in `Services`, so tests run the whole flow with fakes."""

import asyncio
import hashlib
import json
import os
import shutil
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import benchmark
import config
import jobs
import lyrics as lyrics_mod
from judge import judge_clip, sort_clips
from llm import Llm
from models import ClipView, Project, Shot, ShotView, SongAnalysis, SongView, WordTiming
from planner import AI_PICK_INDEX, plan_clips


@dataclass
class Services:
    llm: Llm
    prepare_song: Callable[[Path, Path], Path]
    make_proxy: Callable[[Path, Path], Path]
    thumbnail: Callable[[Path, float, Path], Path]
    probe_duration: Callable[[Path], float]
    analyse_song: Callable[..., Any]
    analyse_song_fallback: Callable[[Path], Any]
    waveform_peaks: Callable[[Path], list[float]]
    song_energy: Callable[[Path], list[float]]
    isolate_vocals: Callable[[Path, Path], Path]
    align_words: Callable[[Path, str], list]
    vocal_peaks: Callable[[Path], list[float]]
    analyse_footage: Callable[..., list[Shot]]
    ensure_chorus: Callable[..., Any]
    find_moments: Callable[..., list]
    assign_pack: Callable[[int], tuple[str, str]]
    looks: Callable[[], dict]
    build_project: Callable[..., Project]
    render_clip: Callable[[Project, Path], Path]
    # per-file footage analysis → (unsplit shots, "gemini" | "motion"); enables the cross-job cache
    analyse_footage_file: Callable[..., tuple[list[Shot], str]] | None = None
    # small 360p / 2 fps copy that Gemini watches instead of the proxy (much less to upload)
    make_analysis_copy: Callable[[Path, Path], Path] | None = None
    # several files per Gemini request: [(proxy, small copy | None)] → [(shots, "gemini" | "motion")]
    analyse_footage_batch: Callable[..., list[tuple[list[Shot], str]]] | None = None
    # small copy of a rendered clip (with sound) that the judge watches instead of the full MP4
    make_judge_copy: Callable[[Path, Path], Path] | None = None
    # code measurements of a rendered clip (measure.py), compared with the TikTok benchmark's winners
    measure: Callable[[Path], Any] | None = None
    # no footage: the lyric-derived symbol (llm, lyrics, out_dir, debug_dir) → metadata | None (tasks/visualizer.md)
    make_symbol: Callable[..., dict | None] | None = None


def song_energy(wav: Path) -> list[float]:
    """Loudness per second, 0–1 (used to rank candidate moments)."""
    import librosa
    import numpy as np

    y, sr = librosa.load(wav, sr=22050, mono=True)
    rms = librosa.feature.rms(y=y, frame_length=sr, hop_length=sr)[0]
    top = float(np.max(rms)) if rms.size else 0.0
    return [round(float(v) / top, 3) for v in rms] if top > 0 else []


def real_services() -> Services:
    """The real implementations. Lane B's modules are imported here, not at module load."""
    from analysis import footage, markers, media, song, symbol, voice
    import packs
    import project
    import render
    from llm import GeminiLlm
    import measure

    return Services(
        llm=GeminiLlm(),
        prepare_song=media.prepare_song, make_proxy=media.make_proxy, thumbnail=media.thumbnail,
        probe_duration=media.probe_duration,
        analyse_song=song.analyse_song, analyse_song_fallback=song.analyse_song_fallback,
        waveform_peaks=song.waveform_peaks, song_energy=song_energy,
        isolate_vocals=voice.isolate_vocals, align_words=voice.align_words, vocal_peaks=voice.vocal_peaks,
        analyse_footage=footage.analyse_footage,
        ensure_chorus=markers.ensure_chorus, find_moments=markers.find_moments,
        assign_pack=packs.assign, looks=lambda: packs.LOOKS,
        build_project=project.build_project, render_clip=render.render_clip,
        analyse_footage_file=footage.analyse_file, make_analysis_copy=media.analysis_copy,
        analyse_footage_batch=footage.analyse_batch, make_judge_copy=media.judge_copy, measure=measure.measure,
        make_symbol=symbol.make_symbol,
    )


async def run_job(job: jobs.Job, services: Services | None = None) -> None:
    await asyncio.to_thread(run_job_sync, job, services)


def _mmss(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def _save(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(data, "model_dump_json"):
        path.write_text(data.model_dump_json(indent=1), encoding="utf-8")
    else:
        path.write_text(json.dumps(
            [d.model_dump(mode="json") if hasattr(d, "model_dump") else d for d in data]
            if isinstance(data, list) else data, ensure_ascii=False, indent=1), encoding="utf-8")


def _url(job_id: str, rel: str) -> str:
    return f"{config.API_BASE}/files/{job_id}/{rel}"


def _facts(p: Project) -> dict:
    sung = sum(w.end - w.start for line in p.captions for w in line.words)
    first_word = min((w.start for line in p.captions for w in line.words), default=None)
    return {
        # what kind of reel this is, so the judge scores it against its own goal (docs/editing-rules.md, Judge)
        "reel_kind": p.visual.mode if p.visual else "edit",
        "format": "16:9" if p.width > p.height else "9:16",
        "hook_in_first_2s": p.part in ("chorus", "hook", "prechorus_chorus") or (first_word or 99) < 2.0,
        "cuts": max(len(p.shots) - 1, 0),
        "caption_coverage_pct": round(100 * sung / p.length) if p.length else 0,
        "part": p.part,
        "length": p.length,
    }


# ---------- footage prep: proxies in parallel, cached across jobs ----------

PROXY_WORKERS = 3
PROXY_VERSION = "2"  # bump whenever media.make_proxy's output changes (size, codec, fps), so old proxies aren't reused


def link_or_copy(src: Path, dst: Path) -> None:
    """Hard link (instant, no extra disk) when src and dst share a drive, else copy."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def fingerprint(f: Path, salt: str = "") -> str:
    """Cheap content fingerprint: size + first and last MiB (+ a salt naming what the cached result depends on)."""
    size = f.stat().st_size
    h = hashlib.sha1(f"{salt}|{size}|".encode())
    with f.open("rb") as fh:
        h.update(fh.read(1 << 20))
        if size > 2 << 20:
            fh.seek(-(1 << 20), os.SEEK_END)
            h.update(fh.read(1 << 20))
    return h.hexdigest()[:20]


def footage_key(f: Path) -> str:
    return fingerprint(f, f"proxy{PROXY_VERSION}")


def _cache(kind: str) -> Path:
    d = config.OUT / "cache" / kind
    d.mkdir(parents=True, exist_ok=True)
    return d


PROMPTS_DIR = Path(__file__).parent / "prompts"


def _prompt_version(name: str) -> str:
    """Cached LLM answers are only valid for the prompt that produced them."""
    p = PROMPTS_DIR / f"{name}.md"
    return hashlib.sha1(p.read_bytes()).hexdigest()[:10] if p.is_file() else "none"


def shots_salt() -> str:
    """Cached Gemini shots depend on both footage prompts (one file per request, and the batch of 10)."""
    return f"shots|{_prompt_version('footage')}|{_prompt_version('footage_batch')}"


def _write_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(f".{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


SONG_CACHE_VERSION = "allin1-1"


class ProxyMaker:
    """One 1080p proxy per footage file, made in the background (PROXY_WORKERS at a time) while the AI works, and
    on demand (`ensure`) for the files a clip is about to render. Reuses out/cache/proxies. A proxy is named after
    its footage file (`<stem>.mp4`), so proxy names map back to the originals."""

    def __init__(self, s: Services, files: list[Path], proxy_dir: Path):
        self.s, self.proxy_dir, self.cache = s, proxy_dir, _cache("proxies")
        self.by_name = {f"{f.stem}.mp4": f for f in files}
        self.keys = {f: footage_key(f) for f in files}
        self.locks = {k: threading.Lock() for k in set(self.keys.values())}  # identical files: made once
        self.hits = 0
        self._pool: ThreadPoolExecutor | None = None
        self._futures: list = []

    def ensure(self, name: str) -> Path:
        """The proxy for proxy name `name`, making it now if needed (waits if another thread is making it)."""
        f = self.by_name[name]
        dst = self.proxy_dir / name
        cached = self.cache / f"{self.keys[f]}.mp4"
        with self.locks[self.keys[f]]:
            if dst.is_file():
                return dst
            if cached.is_file():
                self.hits += 1
            else:
                tmp = self.cache / f"{cached.stem}.{uuid.uuid4().hex[:8]}.tmp.mp4"
                self.s.make_proxy(f, tmp)
                os.replace(tmp, cached)
            link_or_copy(cached, dst)
        return dst

    def start(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=PROXY_WORKERS)
        self._futures = [self._pool.submit(self.ensure, n) for n in self.by_name]

    def wait_all(self) -> list[Path]:
        """Every proxy (raises the first error). Starts the background work if it isn't running."""
        if self._pool is None:
            self.start()
        paths = [fu.result() for fu in self._futures]
        self._pool.shutdown(wait=True)
        return paths


def prepare_proxies(s: Services, files: list[Path], proxy_dir: Path) -> tuple[list[Path], int]:
    """Every proxy now (blocking). Returns (proxies, cache hits)."""
    maker = ProxyMaker(s, files, proxy_dir)
    proxies = maker.wait_all()
    return proxies, maker.hits


def _footage_cached(s: Services, files: dict[str, Path], keys: dict[str, str], debug: Path,
                    job: jobs.Job) -> list[Shot]:
    """Gemini's shots per file, reused across jobs. Files not cached yet go to Gemini as small copies, BATCH per
    request when the batch call is available. Motion-scan fallbacks aren't cached (Gemini is asked again)."""
    from analysis.footage import BATCH, split_long

    cache = _cache("shots")
    cache_file = {name: cache / f"{keys[name]}.json" for name in files}
    name_of = {f: name for name, f in files.items()}
    results: dict[str, list[Shot]] = {}
    for name in files:
        f = cache_file[name]
        if f.is_file():
            results[name] = [Shot.model_validate(d).model_copy(update={"footage": name})
                             for d in json.loads(f.read_text(encoding="utf-8"))]
    hits = len(results)
    todo = [f for name, f in files.items() if name not in results]

    def small(p: Path) -> Path | None:
        if s.make_analysis_copy is None:
            return None
        try:
            return s.make_analysis_copy(p, debug.parent / "analysis_copies" / name_of[p])
        except Exception:  # noqa: BLE001 — Gemini watches the proxy instead
            return None

    def keep(p: Path, shots: list[Shot], source: str) -> None:
        name = name_of[p]  # analysed from the original; the shots name its proxy
        shots = [sh.model_copy(update={"footage": name}) for sh in shots]
        results[name] = shots
        if source == "gemini":
            _write_json(cache_file[name], [sh.model_dump(mode="json") for sh in shots])

    with ThreadPoolExecutor(max_workers=4) as pool:
        uploads = list(pool.map(small, todo))
    items = list(zip(todo, uploads))
    if s.analyse_footage_batch is not None:
        batches = [items[i:i + BATCH] for i in range(0, len(items), BATCH)]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for batch, answers in zip(batches, pool.map(lambda b: s.analyse_footage_batch(s.llm, b, debug), batches)):
                for (p, _), (shots, source) in zip(batch, answers):
                    keep(p, shots, source)
    else:
        def one(item: tuple[Path, Path | None]) -> None:
            p, up = item
            keep(p, *s.analyse_footage_file(s.llm, p, debug, upload=up))
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(one, items))

    if hits:
        jobs.log(job, f"Footage analysis for {hits} of {len(files)} files from cache")
    return split_long([sh for name in files for sh in results.get(name, [])])


def run_job_sync(job: jobs.Job, services: Services | None = None) -> None:
    try:
        _run(job, services or real_services())
    except Exception as e:  # anything without a fallback: fail with a readable message
        job.status = "failed"
        job.error = f"Something went wrong: {e}"
        jobs.log(job, job.error)


def _benchmark_brief(job: jobs.Job, bench_id: str | None):
    """The job's TikTok trend brief, waiting at most benchmark.PLAN_GRACE_S for a running scan. Never raises."""
    if not bench_id:
        return None
    try:
        brief = benchmark.wait(bench_id, benchmark.PLAN_GRACE_S)
        view = benchmark.get(bench_id)
    except Exception as e:  # noqa: BLE001 — the benchmark can't break a job
        brief, view = None, None
        jobs.log(job, f"TikTok benchmark skipped: {e}")
    if brief:
        jobs.log(job, f"Benchmarked against {brief.n_videos} TikToks ({brief.query})")
        for r in brief.rules[:3]:
            jobs.log(job, f"On TikTok now: {r.text}: winners {r.winners}, others {r.others}")
        jobs.set_step(job, "trends", "done")
        return brief
    if view and view.status in ("scanning", "watching"):
        jobs.log(job, "TikTok benchmark not ready; planning without it")
    elif view:
        jobs.log(job, f"TikTok benchmark skipped: {view.message}")
    jobs.set_step(job, "trends", "skipped")
    return None


def _run(job: jobs.Job, s: Services) -> None:
    data, out = config.DATA / job.id, config.OUT / job.id
    debug, analysis = out / "debug", out / "analysis"
    for d in (out / "proxies", out / "thumbs", debug, analysis):
        d.mkdir(parents=True, exist_ok=True)
    lyrics_text = (data / "lyrics.txt").read_text(encoding="utf-8")
    lines = lyrics_mod.lines(lyrics_text)

    # ---- TikTok benchmark: scanned before Generate; only waited for right before planning ----
    bench_id = getattr(job, "benchmark_id", None)
    jobs.set_step(job, "trends", "active" if bench_id else "skipped")

    # ---- prepare ----
    jobs.set_step(job, "song", "active")
    jobs.log(job, "Preparing the song and footage")
    song_src = next(data.glob("song.*"))
    wav = s.prepare_song(song_src, out / "song.wav")
    originals = sorted((data / "footage").iterdir())
    by_name = {f"{f.stem}.mp4": f for f in originals}  # proxy name → original
    proxy_maker = ProxyMaker(s, originals, out / "proxies")
    proxy_maker.start()  # in the background: the AI works from the originals meanwhile
    salt = shots_salt()
    shot_keys = {name: fingerprint(f, salt) for name, f in by_name.items()}
    song_key = fingerprint(song_src, SONG_CACHE_VERSION)
    vocals_key = fingerprint(song_src, "vocals")
    words_key = hashlib.sha1(f"{vocals_key}|{lyrics_text}".encode("utf-8")).hexdigest()[:20]
    durations = {name: s.probe_duration(f) for name, f in by_name.items()}
    # too little footage (or none): the 16:9 generated-image visualizer; the clips aren't watched or used
    from project import GENERATED_UNDER_S
    generated = sum(durations.values()) < GENERATED_UNDER_S
    jobs.log(job, f"Preparing {len(originals)} footage file{'s' if len(originals) != 1 else ''}")

    # ---- analyse in parallel ----
    def song_task():
        cached = _cache("song") / f"{song_key}.json"
        if cached.is_file():
            song = SongAnalysis.model_validate_json(cached.read_text(encoding="utf-8"))
            jobs.log(job, "Song structure from cache")
        else:
            try:
                song = s.analyse_song(wav, debug)
                _write_json(cached, song.model_dump(mode="json"))  # only allin1's answer; the fallback is retried
            except Exception as e:
                jobs.log(job, f"Song analysis failed ({e}); using the fallback beat tracker")
                song = s.analyse_song_fallback(wav)
        jobs.log(job, f"Tempo {song.bpm:.0f} BPM, {len(song.beats)} beats")
        job.song = SongView(duration=song.duration, peaks=s.waveform_peaks(wav), beats=song.beats,
                            sections=song.sections)
        return song

    def lyrics_task():
        jobs.set_step(job, "lyrics", "active")
        cached_vocals = _cache("vocals") / f"{vocals_key}.mp3"
        vocals = out / "vocals.mp3"
        if cached_vocals.is_file():
            link_or_copy(cached_vocals, vocals)
        else:
            vocals = s.isolate_vocals(wav, vocals)
            link_or_copy(vocals, cached_vocals)
        cached_words = _cache("words") / f"{words_key}.json"
        if cached_words.is_file():
            words = [WordTiming.model_validate(w) for w in json.loads(cached_words.read_text(encoding="utf-8"))]
            jobs.log(job, f"Timed {len(words)} sung words (from cache)")
        else:
            try:
                words = s.align_words(vocals, lyrics_text)
                _write_json(cached_words, [w.model_dump(mode="json") for w in words])
                jobs.log(job, f"Timed {len(words)} sung words")
            except Exception as e:
                words = []
                jobs.log(job, f"{e}. Clips will have no captions.")
        try:
            peaks = s.vocal_peaks(vocals)
        except Exception:
            peaks = []
        jobs.set_step(job, "lyrics", "done")
        return words, peaks

    def footage_task():
        jobs.set_step(job, "footage", "active")
        if generated:
            jobs.log(job, "No footage: making a music visualizer" if not originals else
                     f"Less than 20 s of footage ({sum(durations.values()):.0f} s): making a lyric visualizer with a "
                     "generated image instead")
            jobs.set_step(job, "footage", "done")
            return []
        jobs.log(job, "Watching the footage")
        if s.analyse_footage_file is None:
            shots = s.analyse_footage(s.llm, proxy_maker.wait_all(), debug, workers=4)
        else:
            shots = _footage_cached(s, by_name, shot_keys, debug, job)

        def thumb(shot: Shot) -> None:
            try:
                s.thumbnail(by_name[shot.footage], (shot.start + shot.end) / 2,
                            out / "thumbs" / f"{shot.id}.jpg")
            except Exception:
                pass

        with ThreadPoolExecutor(max_workers=4) as tp:
            list(tp.map(thumb, shots))
        job.shots = [ShotView(id=sh.id, thumb_url=_url(job.id, f"thumbs/{sh.id}.jpg"), score=sh.score,
                              tags=sh.tags, footage=sh.footage, start=sh.start, end=sh.end) for sh in shots]
        per_file = {}
        for sh in shots:
            per_file[sh.footage] = per_file.get(sh.footage, 0) + 1
        for name, n in per_file.items():
            jobs.log(job, f"Split {name} into {n} shots")
        jobs.set_step(job, "footage", "done")
        return shots

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_song, f_lyrics, f_footage = pool.submit(song_task), pool.submit(lyrics_task), pool.submit(footage_task)
        song = f_song.result()
        words, vocal_peaks = f_lyrics.result()
        shots = f_footage.result()

    song = s.ensure_chorus(song, words, lines)
    energy = s.song_energy(wav)
    moments = s.find_moments(song, words, energy)
    if not moments:
        raise RuntimeError("No usable moment found in the song")
    job.moments = moments
    job.song = SongView(duration=song.duration, peaks=job.song.peaks if job.song else [], beats=song.beats,
                        sections=song.sections)
    for sec in song.sections:
        if sec.label == "chorus":
            jobs.log(job, f"Chorus found at {_mmss(sec.start)}")
    jobs.set_step(job, "song", "done")
    for name, value in (("song", song), ("words", words), ("shots", shots), ("moments", moments),
                        ("vocal_peaks", vocal_peaks), ("footage_durations", durations)):
        _save(analysis / f"{name}.json", value)

    brief = _benchmark_brief(job, bench_id)
    trends = benchmark.brief_text(brief)
    if brief:
        _save(analysis / "trends.json", brief)

    # ---- plan ----
    job.status = "planning"
    jobs.set_step(job, "plan", "active")
    # Trend versions change the cut pace, so they need the normal beat-cut edit (enough footage for it)
    from project import COLLAGE_UNDER_S
    trend = benchmark.trend_edit(brief)
    if trend and sum(durations.values()) < COLLAGE_UNDER_S:
        jobs.log(job, f"Under {COLLAGE_UNDER_S:.0f} s of footage: no TikTok trend versions (they change the cut pace)")
        trend = None
    plans = plan_clips(s.llm, moments=moments, shots=shots, user_length=job.clip_length, debug_dir=debug,
                       trends=trends, hashtags=brief.hashtags if brief else None, trend=trend)
    _save(analysis / "plans.json", plans)
    job.looks = s.looks()
    for i, p in enumerate(plans.clips):
        cid = f"c{i + 1}"
        jobs.add_clip(job, ClipView(clip_id=cid, status="planned", part=p.part, length=p.length,
                                    ai_pick=i >= AI_PICK_INDEX, reason=p.reason, tiktok_caption=p.tiktok_caption,
                                    trend=p.trend is not None))
        jobs.log(job, f"Plan {i + 1}: {p.style}, {p.part.replace('_', ' + ')} at {_mmss(p.start)}, {p.length:.0f}s")
    jobs.set_step(job, "plan", "done")

    # ---- no footage: lyric-derived symbols, a different object for each image draft (user, 13 Dec) ----
    symbol_meta = None
    if generated and s.make_symbol is not None:
        symbol_meta = s.make_symbol(s.llm, lyrics_text, out, debug)
        if symbol_meta:
            many = symbol_meta.get("symbols") or []
            if len(many) > 1:
                jobs.log(job, "Chosen symbols: " + "; ".join(x["symbol"].rstrip(".") for x in many))
            else:
                jobs.log(job, f"Chosen symbol: {symbol_meta['symbol'].rstrip('.')}. "
                              f"{symbol_meta.get('mapping', '')}".strip())
    image_drafts = 0  # image drafts so far: each takes the next object

    # ---- build, render, judge each clip ----
    job.status = "rendering"
    jobs.set_step(job, "render", "active")
    judging = ThreadPoolExecutor(max_workers=1)  # judges clip N while clip N+1 renders
    verdicts = []

    def judge(i: int, cid: str, cdir: Path, project: Project, fallback: str) -> None:
        clip = job.clips[cid]
        jobs.set_step(job, "judge", "active")
        watch = cdir / "clip.mp4"
        if s.make_judge_copy is not None:
            try:
                watch = s.make_judge_copy(cdir / "clip.mp4", cdir / "judge.mp4")
            except Exception:  # noqa: BLE001 — the judge watches the full clip instead
                watch = cdir / "clip.mp4"
        score, reason = judge_clip(s.llm, watch, _facts(project), debug, clip_id=cid, fallback_reason=fallback,
                                   trends=trends)
        clip.score, clip.reason = score, reason
        if project.part and clip.trend and brief and brief.profile and s.measure is not None:
            try:  # a tag on the card, never part of the score
                ours = s.measure(cdir / "clip.mp4")
                if ours:
                    n, total, notes = benchmark.trend_fit(ours, brief.profile, project.part)
                    clip.trend_fit, clip.trend_notes = f"{n}/{total}", notes
                    jobs.log(job, f"Clip {i + 1} (TikTok trend version) shares {n} of {total} winning patterns")
            except Exception:  # noqa: BLE001 — no tag, nothing else changes
                pass
        jobs.log(job, f"Scored clip {i + 1}: {score:.1f}/10" if score is not None else
                 f"Could not score clip {i + 1}")

    for i, p in enumerate(plans.clips):
        cid = f"c{i + 1}"
        clip = job.clips[cid]
        clip.status = "rendering"
        try:
            pack, look = s.assign_pack(i)
            project = s.build_project(job_id=job.id, clip_id=cid, plan=p, song=song, words=words, shots=shots,
                                      footage_durations=durations, vocal_peaks=vocal_peaks,
                                      caption_style=job.caption_style, pack=pack, look=look, seed=i + 1,
                                      ai_pick=i >= AI_PICK_INDEX,
                                      **({"visual_styles": job.visual_styles, "symbol_placement": job.symbol_placement}
                                         if generated else {}))
            if symbol_meta and project.visual is not None:
                project.visual.symbol = "symbol.png"
                project.visual.artwork = symbol_meta.get("artwork")
                project.visual.accent = symbol_meta.get("accent")
                many = symbol_meta.get("symbols") or []
                if many and project.visual.object != "cd":
                    pick = many[image_drafts % len(many)]
                    image_drafts += 1
                    project.visual.symbol = pick["file"]
                    project.visual.accent = pick.get("accent", project.visual.accent)
            clip.width, clip.height = project.width, project.height
            cdir = out / cid
            cdir.mkdir(parents=True, exist_ok=True)
            text = project.model_dump_json(indent=1)
            (cdir / "project.v0.json").write_text(text, encoding="utf-8")
            (cdir / "project.json").write_text(text, encoding="utf-8")
            for name in sorted({Path(sh.footage).name for sh in project.shots}):
                if name in by_name:
                    proxy_maker.ensure(name)  # only this clip's footage; the rest keeps coming in the background
            s.render_clip(project, cdir / "clip.mp4")
        except Exception as e:
            clip.status = "failed"
            jobs.log(job, f"Clip {i + 1} failed: {e}")
            continue
        clip.status = "ready"
        clip.length = project.length
        clip.video_url = _url(job.id, f"{cid}/clip.mp4?v={project.version}")
        jobs.log(job, f"Rendered clip {i + 1}")
        verdicts.append(judging.submit(judge, i, cid, cdir, project, p.reason))
    jobs.set_step(job, "render", "done")
    for v in verdicts:
        v.result()
    judging.shutdown(wait=True)
    proxy_maker.wait_all()  # the editor can swap in any shot

    if not any(c.status == "ready" for c in job.clips.values()):
        raise RuntimeError("No clip could be rendered")
    job.status = "judging"
    sort_clips(job)
    jobs.set_step(job, "judge", "done")
    job.status = "done"
    jobs.log(job, "All clips are ready")
