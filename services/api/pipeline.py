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

import config
import jobs
import lyrics as lyrics_mod
from judge import judge_clip, sort_clips
from llm import Llm
from models import ClipView, Project, Shot, ShotView, SongView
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
    from analysis import footage, markers, media, song, voice
    import packs
    import project
    import render
    from llm import GeminiLlm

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


def footage_key(f: Path) -> str:
    """Cheap content fingerprint: size + first and last MiB (+ the proxy settings version)."""
    size = f.stat().st_size
    h = hashlib.sha1(f"{PROXY_VERSION}|{size}|".encode())
    with f.open("rb") as fh:
        h.update(fh.read(1 << 20))
        if size > 2 << 20:
            fh.seek(-(1 << 20), os.SEEK_END)
            h.update(fh.read(1 << 20))
    return h.hexdigest()[:20]


def prepare_proxies(s: Services, files: list[Path], proxy_dir: Path) -> tuple[list[Path], int]:
    """One proxy per footage file, PROXY_WORKERS at a time; reuses out/cache/proxies. Returns (proxies, cache hits)."""
    cache = config.OUT / "cache" / "proxies"
    cache.mkdir(parents=True, exist_ok=True)

    keys = {f: footage_key(f) for f in files}
    locks = {k: threading.Lock() for k in set(keys.values())}  # identical files: made once, not raced

    def one(f: Path) -> tuple[Path, bool]:
        cached = cache / f"{keys[f]}.mp4"
        with locks[keys[f]]:
            hit = cached.is_file()
            if not hit:
                tmp = cache / f"{cached.stem}.{uuid.uuid4().hex[:8]}.tmp.mp4"
                s.make_proxy(f, tmp)
                os.replace(tmp, cached)
        dst = proxy_dir / f"{f.stem}.mp4"
        link_or_copy(cached, dst)
        return dst, hit

    with ThreadPoolExecutor(max_workers=PROXY_WORKERS) as pool:
        results = list(pool.map(one, files))
    return [p for p, _ in results], sum(hit for _, hit in results)


def run_job_sync(job: jobs.Job, services: Services | None = None) -> None:
    try:
        _run(job, services or real_services())
    except Exception as e:  # anything without a fallback: fail with a readable message
        job.status = "failed"
        job.error = f"Something went wrong: {e}"
        jobs.log(job, job.error)


def _run(job: jobs.Job, s: Services) -> None:
    data, out = config.DATA / job.id, config.OUT / job.id
    debug, analysis = out / "debug", out / "analysis"
    for d in (out / "proxies", out / "thumbs", debug, analysis):
        d.mkdir(parents=True, exist_ok=True)
    lyrics_text = (data / "lyrics.txt").read_text(encoding="utf-8")
    lines = lyrics_mod.lines(lyrics_text)

    # ---- prepare ----
    jobs.set_step(job, "song", "active")
    jobs.log(job, "Preparing the song and footage")
    song_src = next(data.glob("song.*"))
    wav = s.prepare_song(song_src, out / "song.wav")
    proxies, hits = prepare_proxies(s, sorted((data / "footage").iterdir()), out / "proxies")
    durations = {p.name: s.probe_duration(p) for p in proxies}
    jobs.log(job, f"Prepared {len(proxies)} footage file{'s' if len(proxies) != 1 else ''}"
                  + (f" ({hits} from cache)" if hits else ""))

    # ---- analyse in parallel ----
    def song_task():
        try:
            song = s.analyse_song(wav, debug)
        except Exception as e:
            jobs.log(job, f"Song analysis failed ({e}); using the fallback beat tracker")
            song = s.analyse_song_fallback(wav)
        jobs.log(job, f"Tempo {song.bpm:.0f} BPM, {len(song.beats)} beats")
        job.song = SongView(duration=song.duration, peaks=s.waveform_peaks(wav), beats=song.beats,
                            sections=song.sections)
        return song

    def lyrics_task():
        jobs.set_step(job, "lyrics", "active")
        vocals = s.isolate_vocals(wav, out / "vocals.mp3")
        try:
            words = s.align_words(vocals, lyrics_text)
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
        jobs.log(job, "Watching the footage")
        shots = s.analyse_footage(s.llm, proxies, debug, workers=4)
        for shot in shots:
            thumb = out / "thumbs" / f"{shot.id}.jpg"
            try:
                s.thumbnail(out / "proxies" / shot.footage, (shot.start + shot.end) / 2, thumb)
            except Exception:
                pass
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

    # ---- plan ----
    job.status = "planning"
    jobs.set_step(job, "plan", "active")
    plans = plan_clips(s.llm, moments=moments, shots=shots, user_length=job.clip_length, debug_dir=debug)
    _save(analysis / "plans.json", plans)
    job.looks = s.looks()
    for i, p in enumerate(plans.clips):
        cid = f"c{i + 1}"
        jobs.add_clip(job, ClipView(clip_id=cid, status="planned", part=p.part, length=p.length,
                                    ai_pick=i == AI_PICK_INDEX, reason=p.reason, tiktok_caption=p.tiktok_caption))
        jobs.log(job, f"Plan {i + 1}: {p.style}, {p.part.replace('_', ' + ')} at {_mmss(p.start)}, {p.length:.0f}s")
    jobs.set_step(job, "plan", "done")

    # ---- build, render, judge each clip ----
    job.status = "rendering"
    jobs.set_step(job, "render", "active")
    for i, p in enumerate(plans.clips):
        cid = f"c{i + 1}"
        clip = job.clips[cid]
        clip.status = "rendering"
        try:
            pack, look = s.assign_pack(i)
            project = s.build_project(job_id=job.id, clip_id=cid, plan=p, song=song, words=words, shots=shots,
                                      footage_durations=durations, vocal_peaks=vocal_peaks,
                                      caption_style=job.caption_style, pack=pack, look=look, seed=i + 1,
                                      ai_pick=i == AI_PICK_INDEX)
            cdir = out / cid
            cdir.mkdir(parents=True, exist_ok=True)
            text = project.model_dump_json(indent=1)
            (cdir / "project.v0.json").write_text(text, encoding="utf-8")
            (cdir / "project.json").write_text(text, encoding="utf-8")
            s.render_clip(project, cdir / "clip.mp4")
        except Exception as e:
            clip.status = "failed"
            jobs.log(job, f"Clip {i + 1} failed: {e}")
            continue
        clip.status = "ready"
        clip.length = project.length
        clip.video_url = _url(job.id, f"{cid}/clip.mp4?v={project.version}")
        jobs.log(job, f"Rendered clip {i + 1}")

        jobs.set_step(job, "judge", "active")
        score, reason = judge_clip(s.llm, cdir / "clip.mp4", _facts(project), debug, clip_id=cid,
                                   fallback_reason=p.reason)
        clip.score, clip.reason = score, reason
        jobs.log(job, f"Scored clip {i + 1}: {score:.1f}/10" if score is not None else
                 f"Could not score clip {i + 1}")
    jobs.set_step(job, "render", "done")

    if not any(c.status == "ready" for c in job.clips.values()):
        raise RuntimeError("No clip could be rendered")
    job.status = "judging"
    sort_clips(job)
    jobs.set_step(job, "judge", "done")
    job.status = "done"
    jobs.log(job, "All clips are ready")
