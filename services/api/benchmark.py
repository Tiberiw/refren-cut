"""TikTok benchmark: Gemini watches the top TikToks of a genre (fetched by tiktok.py) and code distils what the
winners do differently into a short trend brief for the planner, the judge and the UI."""

import hashlib
import json
import re
import statistics
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

import config
from llm import Llm, LlmError, load_prompt
from models import (BenchmarkView, Measures, TikTokVideo, TopVideo, TrendBrief, TrendEdit, TrendRule,
                    VideoEdit)

BATCH = 10
MAX_WATCH_S = 120      # longer videos aren't short-form edits; Gemini skips them
MIN_VIEWS = 1000
GENERIC_TAGS = {"fyp", "foryou", "foryoupage", "fy", "viral", "trending", "tiktok", "xyzbca", "fypシ", "fypage"}
MAX_RULES, MIN_RULES = 8, 3
PROPORTION_GAP, MEAN_GAP = 0.15, 0.20


class _WatchAnswer(BaseModel):
    videos: list[VideoEdit]


# ---------- watch ----------

def watch(llm: Llm, videos: list[TikTokVideo], folder: Path, debug: Path, *, workers: int = 3) -> dict[str, VideoEdit]:
    """Gemini watches every downloaded video, BATCH per request. A failed batch is skipped."""
    ready = [v for v in videos if v.mp4 and v.duration <= MAX_WATCH_S]
    batches = [ready[i:i + BATCH] for i in range(0, len(ready), BATCH)]

    def one(batch: list[TikTokVideo]) -> dict[str, VideoEdit]:
        listing = "\n".join(f"{i + 1}. {v.mp4} ({v.duration:.0f} s) by @{v.author}" for i, v in enumerate(batch))
        try:
            ans = llm.generate_json(tag=f"tiktok-watch-{batch[0].id}",
                                    prompt=load_prompt("tiktok_watch", count=len(batch), files=listing),
                                    schema=_WatchAnswer, files=[folder / v.mp4 for v in batch], debug_dir=debug)
        except LlmError:
            return {}
        return {batch[e.index - 1].id: e for e in ans.videos if 1 <= e.index <= len(batch)}

    out: dict[str, VideoEdit] = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for part in pool.map(one, batches):
            out.update(part)
    return out


# ---------- distil ----------

def engagement(v: TikTokVideo) -> float:
    return round((v.shares + v.saves) / v.views, 6) if v.views else 0.0


def _groups(videos: list[TikTokVideo]) -> tuple[list[TikTokVideo], list[TikTokVideo]]:
    ranked = sorted(videos, key=engagement, reverse=True)
    n = len(ranked)
    if n < 2:
        return ranked, []
    k = max(1, round(n * 0.2)) if n >= 10 else n // 2
    return ranked[:k], ranked[-k:]


def _features(v: TikTokVideo, e: VideoEdit | None, m: Measures | None = None) -> dict[str, float]:
    """Cut pace, cuts on a beat and hook time come from code (measure.py); Gemini sees ~1 frame a second and
    misses fast cuts, so its cut counts are never used. Gemini's hook time only stands in when there is no
    measurement. Captions, text hook, part, faces and format come from Gemini."""
    f: dict[str, float] = {"duration": v.duration}
    if e:
        f.update(opens_on_hook=float(e.part in ("chorus", "hook", "drop")), hook_s=e.hook_s,
                 caption_words=e.caption_words, karaoke=float(e.karaoke), text_hook=float(e.text_hook),
                 face_first_2s=float(e.face_first_2s))
    if m:
        f["cuts_per_s"] = m.cuts_per_s
        if m.on_beat is not None:
            f["on_beat"] = m.on_beat
        if m.hook_s is not None:
            f["hook_s"] = m.hook_s
    return f


# key → (label, proportion?)
_LABELS: dict[str, tuple[str, bool]] = {
    "opens_on_hook": ("Open on the chorus, hook or drop", True),
    "hook_s": ("Seconds until the hook", False),
    "cuts_per_s": ("Cuts per second", False),
    "on_beat": ("Cuts on a beat", True),
    "caption_words": ("Caption words per line", False),
    "karaoke": ("Word-by-word karaoke captions", True),
    "text_hook": ("A text hook on screen in the first 3 s", True),
    "face_first_2s": ("A face in the first 2 s", True),
    "duration": ("Video length (s)", False),
}


def _fmt(value: float, proportion: bool) -> str:
    return f"{round(value * 100)}%" if proportion else f"{value:.1f}"


def _rules(win: list[dict], rest: list[dict]) -> list[TrendRule]:
    scored = []
    for key, (label, prop) in _LABELS.items():
        w = [f[key] for f in win if key in f]
        o = [f[key] for f in rest if key in f]
        if not w or not o:
            continue
        mw, mo = statistics.mean(w), statistics.mean(o)
        gap = abs(mw - mo) if prop else abs(mw - mo) / max(abs(mo), 1e-6)
        big = gap >= (PROPORTION_GAP if prop else MEAN_GAP)
        scored.append((big, gap if prop else min(gap, 1.0), TrendRule(text=label, winners=_fmt(mw, prop),
                                                                       others=_fmt(mo, prop))))
    scored.sort(key=lambda s: s[1], reverse=True)
    keep = [r for big, _, r in scored if big][:MAX_RULES]
    if len(keep) < MIN_RULES:
        keep += [r for big, _, r in scored if not big][:MIN_RULES - len(keep)]
    return keep


def _format_rule(win: list[VideoEdit], rest: list[VideoEdit]) -> TrendRule | None:
    if not win or not rest:
        return None
    fmt, n = Counter(e.format for e in win).most_common(1)[0]
    share_w, share_o = n / len(win), sum(e.format == fmt for e in rest) / len(rest)
    if fmt == "other" or share_w < 0.4 or share_w - share_o < PROPORTION_GAP:
        return None
    return TrendRule(text=f"Format: {fmt.replace('_', ' ')}", winners=_fmt(share_w, True), others=_fmt(share_o, True))


PROFILE_KEYS = ("cuts_per_s", "on_beat", "hook_s", "duration")


def distil(query: str, country: str, videos: list[TikTokVideo], edits: dict[str, VideoEdit],
           cover_url: Callable[[TikTokVideo], str], scanned_at: str | None = None,
           measures: dict[str, Measures] | None = None) -> TrendBrief:
    measures = measures or {}
    pool = [v for v in videos if v.views >= MIN_VIEWS]
    win, rest = _groups(pool)
    win_f = [_features(v, edits.get(v.id), measures.get(v.id)) for v in win]
    rules = _rules(win_f, [_features(v, edits.get(v.id), measures.get(v.id)) for v in rest])
    # the winners' measured numbers: what the judge compares our clips to (trend match)
    profile = {k: round(statistics.mean(vals), 3) for k in PROFILE_KEYS
               if (vals := [f[k] for v, f in zip(win, win_f) if k in f and (k == "duration" or v.id in measures)])}
    fr = _format_rule([edits[v.id] for v in win if v.id in edits], [edits[v.id] for v in rest if v.id in edits])
    if fr and len(rules) < MAX_RULES:
        rules.append(fr)
    # a tag counts once per video, and only if at least 2 winners use it (no single artist's own tag)
    tags = Counter(t for v in (win or pool) for t in dict.fromkeys(h.lower().lstrip("#") for h in v.hashtags))
    hashtags = [f"#{t}" for t, n in tags.most_common() if n >= 2 and t and t not in GENERIC_TAGS][:8]
    top = [TopVideo(url=v.url, author=v.author, cover_url=cover_url(v) if v.cover else "", views=v.views,
                    engagement=round(engagement(v), 4))
           for v in sorted(pool, key=engagement, reverse=True)[:3]]
    return TrendBrief(query=query, country=country,
                      scanned_at=scanned_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      n_videos=len(pool), n_watched=sum(v.id in edits for v in pool),
                      n_measured=sum(v.id in measures for v in pool), rules=rules, hashtags=hashtags, top=top,
                      profile=profile if measures else {})


TREND_CUT_S = (0.6, 4.0)   # a trend version cuts every this many seconds at most / least


def trend_edit(b: TrendBrief | None) -> TrendEdit | None:
    """How the trend versions are cut: the winners' pace (still on beats) and length, inside our limits."""
    if not b or not b.profile.get("cuts_per_s") or not b.profile.get("duration"):
        return None
    lo, hi = config.LIMITS["ai_length"]
    every = min(max(1 / b.profile["cuts_per_s"], TREND_CUT_S[0]), TREND_CUT_S[1])
    return TrendEdit(cut_every_s=round(every, 2), length=round(min(max(b.profile["duration"], lo), hi)))


def trend_fit(ours: Measures, profile: dict[str, float], part: str) -> tuple[int, int, list[str]]:
    """What a rendered trend version shares with the winners: (matches, checks, one note per check).
    A tag for the card, never part of the score."""
    checks: list[tuple[bool, str]] = []
    if "cuts_per_s" in profile:
        w = profile["cuts_per_s"]
        checks.append((abs(ours.cuts_per_s - w) <= 0.35 * w,
                       f"Cut pace: ours {ours.cuts_per_s:.1f}/s, winners {w:.1f}/s"))
    if "duration" in profile:
        w = profile["duration"]
        checks.append((abs(ours.duration - w) <= 0.25 * w, f"Length: ours {ours.duration:.0f} s, winners {w:.0f} s"))
    if "hook_s" in profile and ours.hook_s is not None:
        w = profile["hook_s"]
        checks.append((ours.hook_s <= w + 1.0, f"Hook: ours at {ours.hook_s:.1f} s, winners at {w:.1f} s"))
    checks.append((part in ("chorus", "hook", "prechorus_chorus"),
                   f"Opens on the {part.replace('_', ' + ')}" + ("" if part in ("chorus", "hook", "prechorus_chorus")
                                                                   else " (winners open on the chorus or hook)")))
    return sum(ok for ok, _ in checks), len(checks), [note for _, note in checks]


def brief_text(b: TrendBrief | None) -> str:
    """The block the planner and judge prompts get as $trends."""
    if b is None:
        return "No TikTok benchmark for this job."
    lines = [f'Benchmark: {b.n_videos} top TikToks for "{b.query}" ({b.country}), scanned {b.scanned_at}; '
             f"code measured cuts, beats and hook time on {b.n_measured} of them, Gemini watched {b.n_watched}.",
             "Winners = the top 20% by (shares + saves) / views; others = the bottom 20%."]
    lines += [f"- {r.text}: winners {r.winners}, others {r.others}" for r in b.rules]
    if b.hashtags:
        lines.append("Hashtags the winners use: " + " ".join(b.hashtags))
    return "\n".join(lines)


# ---------- scans (background, cached per query for 24 h) ----------

N_VIDEOS = 50
PLAN_GRACE_S = 60.0     # how long the planner waits for a scan that is still running
FRESH_S = 24 * 3600
DEFAULT_QUERY = "#muzicaromaneasca #popromanesc #muzicanoua"
DEFAULT_COUNTRY = "RO"
_ID = re.compile(r"^[0-9a-f]{16}$")


@dataclass
class ScanServices:
    fetch: Callable[[str, int, str], list[TikTokVideo]]     # (query, n, country)
    download: Callable[[TikTokVideo, Path], TikTokVideo]
    llm: Llm
    measure: Callable[[Path], Measures | None] | None = None     # None: no code measurements


def real_scan_services() -> ScanServices:
    import tiktok
    from llm import GeminiLlm

    import measure

    return ScanServices(fetch=lambda q, n, c: tiktok.fetch(q, n, country=c),
                        download=lambda v, folder: tiktok.download(v, folder), llm=GeminiLlm(),
                        measure=measure.measure)


_scans: dict[str, BenchmarkView] = {}
_done: dict[str, threading.Event] = {}
_lock = threading.Lock()


def reset() -> None:
    with _lock:
        _scans.clear()
        _done.clear()


def _norm(query: str) -> str:
    return " ".join(query.split())


def key(query: str, country: str = DEFAULT_COUNTRY) -> str:
    return hashlib.sha1(f"{_norm(query).lower()}|{country.upper()}".encode("utf-8")).hexdigest()[:16]


def folder(scan_id: str) -> Path:
    return config.OUT / "cache" / "benchmark" / scan_id


def _from_disk(scan_id: str) -> tuple[BenchmarkView, float] | None:
    f = folder(scan_id) / "brief.json"
    if not _ID.match(scan_id) or not f.is_file():
        return None
    brief = TrendBrief.model_validate_json(f.read_text(encoding="utf-8"))
    view = BenchmarkView(id=scan_id, status="done", message=f"Benchmarked against {brief.n_videos} TikToks",
                         query=brief.query, country=brief.country, brief=brief)
    return view, f.stat().st_mtime


def start(query: str, country: str = DEFAULT_COUNTRY, force: bool = False,
          services: Callable[[], ScanServices] | None = None) -> BenchmarkView:
    """Starts a scan in a background thread, or returns the running one / a fresh cached brief."""
    q, country = _norm(query), (country or DEFAULT_COUNTRY).upper()
    if not q:
        raise ValueError("Add at least one #hashtag, @artist, sound link or search word")
    scan_id = key(q, country)
    with _lock:
        cur = _scans.get(scan_id)
        if cur and cur.status in ("scanning", "watching"):
            return cur
        if not force:
            disk = _from_disk(scan_id)
            if disk and time.time() - disk[1] < FRESH_S:
                _scans[scan_id] = disk[0]
                return disk[0]
        view = BenchmarkView(id=scan_id, status="scanning", message="Fetching the top TikToks", query=q,
                             country=country)
        _scans[scan_id] = view
        _done[scan_id] = threading.Event()
    threading.Thread(target=_scan, args=(scan_id, services or real_scan_services), daemon=True).start()
    return view


def _set(scan_id: str, **update) -> None:
    with _lock:
        _scans[scan_id] = _scans[scan_id].model_copy(update=update)


def _scan(scan_id: str, make_services: Callable[[], ScanServices]) -> None:
    view, d = _scans[scan_id], folder(scan_id)
    try:
        s = make_services()
        videos = s.fetch(view.query, N_VIDEOS, view.country)
        if not videos:
            raise RuntimeError("TikTok returned no videos for this query")
        _set(scan_id, status="watching", message=f"Watching {len(videos)} TikToks")
        with ThreadPoolExecutor(max_workers=8) as tp:
            videos = list(tp.map(lambda v: s.download(v, d / "videos"), videos))
        measured: dict[str, Measures] = {}
        with ThreadPoolExecutor(max_workers=4) as tp:
            todo = [v for v in videos if v.mp4 and v.duration <= MAX_WATCH_S] if s.measure else []
            jobs = {v.id: tp.submit(s.measure, d / "videos" / v.mp4) for v in todo}
            edits = watch(s.llm, videos, d / "videos", d / "debug")   # Gemini meanwhile
            for vid, fut in jobs.items():
                try:
                    if (m := fut.result()) is not None:
                        measured[vid] = m
                except Exception:  # noqa: BLE001 — an unmeasurable video is just left out
                    pass
        brief = distil(view.query, view.country, videos, edits,
                       lambda v: f"{config.API_BASE}/benchmark/{scan_id}/files/videos/{v.cover}",
                       measures=measured)
        d.mkdir(parents=True, exist_ok=True)
        (d / "videos.json").write_text(json.dumps(
            [{**v.model_dump(mode="json"), "edit": edits[v.id].model_dump() if v.id in edits else None,
              "measures": measured[v.id].model_dump() if v.id in measured else None}
             for v in videos], ensure_ascii=False, indent=1), encoding="utf-8")
        (d / "brief.json").write_text(brief.model_dump_json(indent=1), encoding="utf-8")
        _set(scan_id, status="done", message=f"Benchmarked against {brief.n_videos} TikToks", brief=brief)
    except Exception as e:  # noqa: BLE001 — a scan never raises; its view says what went wrong
        _set(scan_id, status="failed", message=str(e) or e.__class__.__name__)
    finally:
        _done[scan_id].set()


def get(scan_id: str) -> BenchmarkView | None:
    with _lock:
        if scan_id in _scans:
            return _scans[scan_id]
    disk = _from_disk(scan_id)
    return disk[0] if disk else None


def wait(scan_id: str, timeout: float) -> TrendBrief | None:
    """The brief once the scan is done, or None if it failed or is still running after `timeout` seconds."""
    ev = _done.get(scan_id)
    if ev:
        ev.wait(timeout)
    v = get(scan_id)
    return v.brief if v and v.status == "done" else None
