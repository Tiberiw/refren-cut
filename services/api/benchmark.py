"""TikTok benchmark: Gemini watches the top TikToks of a genre (fetched by tiktok.py) and code distils what the
winners do differently into a short trend brief for the planner, the judge and the UI."""

import statistics
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from llm import Llm, LlmError, load_prompt
from models import TikTokVideo, TopVideo, TrendBrief, TrendRule, VideoEdit

BATCH = 10
MIN_VIEWS = 1000
GENERIC_TAGS = {"fyp", "foryou", "foryoupage", "fy", "viral", "trending", "tiktok", "xyzbca", "fypシ", "fypage"}
MAX_RULES, MIN_RULES = 8, 3
PROPORTION_GAP, MEAN_GAP = 0.15, 0.20


class _WatchAnswer(BaseModel):
    videos: list[VideoEdit]


# ---------- watch ----------

def watch(llm: Llm, videos: list[TikTokVideo], folder: Path, debug: Path, *, workers: int = 3) -> dict[str, VideoEdit]:
    """Gemini watches every downloaded video, BATCH per request. A failed batch is skipped."""
    ready = [v for v in videos if v.mp4]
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


def _features(v: TikTokVideo, e: VideoEdit | None) -> dict[str, float]:
    f: dict[str, float] = {"duration": v.duration}
    if e:
        f.update(opens_on_hook=float(e.part in ("chorus", "hook", "drop")), hook_s=e.hook_s,
                 cuts_per_s=e.cuts / v.duration if v.duration else 0.0, caption_words=e.caption_words,
                 karaoke=float(e.karaoke), text_hook=float(e.text_hook), face_first_2s=float(e.face_first_2s))
    return f


# key → (label, proportion?)
_LABELS: dict[str, tuple[str, bool]] = {
    "opens_on_hook": ("Open on the chorus, hook or drop", True),
    "hook_s": ("Seconds until the hook", False),
    "cuts_per_s": ("Cuts per second", False),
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
    if share_w < 0.4 or share_w - share_o < PROPORTION_GAP:
        return None
    return TrendRule(text=f"Format: {fmt.replace('_', ' ')}", winners=_fmt(share_w, True), others=_fmt(share_o, True))


def distil(query: str, country: str, videos: list[TikTokVideo], edits: dict[str, VideoEdit],
           cover_url: Callable[[TikTokVideo], str], scanned_at: str | None = None) -> TrendBrief:
    pool = [v for v in videos if v.views >= MIN_VIEWS]
    win, rest = _groups(pool)
    rules = _rules([_features(v, edits.get(v.id)) for v in win], [_features(v, edits.get(v.id)) for v in rest])
    fr = _format_rule([edits[v.id] for v in win if v.id in edits], [edits[v.id] for v in rest if v.id in edits])
    if fr and len(rules) < MAX_RULES:
        rules.append(fr)
    tags = Counter(t.lower().lstrip("#") for v in (win or pool) for t in v.hashtags)
    hashtags = [f"#{t}" for t, _ in tags.most_common() if t and t not in GENERIC_TAGS][:8]
    top = [TopVideo(url=v.url, author=v.author, cover_url=cover_url(v) if v.cover else "", views=v.views,
                    engagement=round(engagement(v), 4))
           for v in sorted(pool, key=engagement, reverse=True)[:3]]
    return TrendBrief(query=query, country=country,
                      scanned_at=scanned_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      n_videos=len(pool), n_watched=sum(v.id in edits for v in pool), rules=rules,
                      hashtags=hashtags, top=top)


def brief_text(b: TrendBrief | None) -> str:
    """The block the planner and judge prompts get as $trends."""
    if b is None:
        return "No TikTok benchmark for this job."
    lines = [f'Benchmark: {b.n_videos} top TikToks for "{b.query}" ({b.country}), scanned {b.scanned_at}; '
             f"Gemini watched {b.n_watched} of them.",
             "Winners = the top 20% by (shares + saves) / views; others = the bottom 20%."]
    lines += [f"- {r.text}: winners {r.winners}, others {r.others}" for r in b.rules]
    if b.hashtags:
        lines.append("Hashtags the winners use: " + " ".join(b.hashtags))
    return "\n".join(lines)
