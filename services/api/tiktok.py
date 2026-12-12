"""TikTok via Apify (clockworks/tiktok-scraper): top videos for sounds, @artists, #hashtags or search words,
with their stats, MP4 and cover. Used by benchmark.py; never called inside a job."""

import re
import time
from pathlib import Path

import httpx

import config
from models import TikTokVideo

APIFY = "https://api.apify.com/v2"
MAX_WAIT_S = 600.0       # a 65-video run with downloads takes 1-6 minutes


# AI-generated music isn't competition worth copying: dropped by Apify's flag or by these tags / caption words.
AI_MUSIC_TAGS = {"aimusic", "aisong", "aisongs", "aigenerated", "aigeneratedmusic", "aicover", "aimusicvideo",
                 "suno", "sunoai", "udio", "udioai", "yonykmusic"}
AI_MUSIC_WORDS = ("suno", "udio", "ai music", "muzica ai", "muzică ai", "generat cu ai", "generată cu ai",
                  "made with ai", "ai generated", "ai-generated")


class TikTokError(RuntimeError):
    pass


def is_ai_music(item: dict) -> bool:
    if item.get("isAiGenerated"):
        return True
    tags = {(h.get("name", "") if isinstance(h, dict) else str(h)).lower() for h in item.get("hashtags") or []}
    text = (item.get("text") or "").lower()
    return bool(tags & AI_MUSIC_TAGS) or any(w in text for w in AI_MUSIC_WORDS)


def parse_query(q: str) -> dict:
    """'#tag @artist https://www.tiktok.com/music/... words' → the actor's input lists."""
    hashtags, profiles, music, words = [], [], [], []
    for tok in q.split():
        if tok.startswith("#") and len(tok) > 1:
            hashtags.append(tok[1:])
        elif tok.startswith("@") and len(tok) > 1:
            profiles.append(tok[1:])
        elif re.match(r"https?://(www\.)?tiktok\.com/music/", tok):
            music.append(tok)
        else:
            words.append(tok)
    return {"hashtags": hashtags, "profiles": profiles, "musicURLs": music,
            "searchQueries": [" ".join(words)] if words else []}


def apify_input(q: str, n: int, country: str = "RO") -> dict:
    parsed = parse_query(q)
    sources = sum(len(v) for v in parsed.values()) or 1
    return {**parsed, "resultsPerPage": max(1, -(-n // sources)), "shouldDownloadVideos": True,
            "shouldDownloadCovers": True, "proxyCountryCode": country}


def _int(v) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def normalise(item: dict) -> TikTokVideo | None:
    stats = item.get("stats") or {}

    def count(key: str) -> int:
        return _int(item.get(key, stats.get(key)))

    vid, views = str(item.get("id") or ""), count("playCount")
    if not vid or views <= 0:
        return None
    meta, music = item.get("videoMeta") or {}, item.get("musicMeta") or {}
    sound = " — ".join(x for x in (music.get("musicName"), music.get("musicAuthor")) if x)
    media = item.get("mediaUrls") or []
    return TikTokVideo(
        id=vid, url=item.get("webVideoUrl") or "", author=(item.get("authorMeta") or {}).get("name") or "",
        caption=item.get("text") or "",
        hashtags=[h.get("name", "") if isinstance(h, dict) else str(h) for h in item.get("hashtags") or []],
        views=views, likes=count("diggCount"), shares=count("shareCount"), comments=count("commentCount"),
        saves=count("collectCount"), duration=float(meta.get("duration") or 0), sound=sound,
        posted=item.get("createTimeISO") or "", video_src=media[0] if media else None,
        cover_src=meta.get("originalCoverUrl") or meta.get("coverUrl"),
    )


def fetch(q: str, n: int, *, country: str = "RO", client: httpx.Client | None = None, poll_s: float = 5.0,
          max_wait_s: float = MAX_WAIT_S) -> list[TikTokVideo]:
    """Starts an Apify run, waits for it (at most max_wait_s, then aborts it), reads its dataset."""
    if not config.APIFY_TOKEN:
        raise TikTokError("APIFY_TOKEN is missing in .env")
    client = client or httpx.Client(timeout=90)
    auth = {"Authorization": f"Bearer {config.APIFY_TOKEN}"}

    def call(method: str, url: str, **kw) -> dict | list:
        try:
            r = client.request(method, url, headers=auth, timeout=90, **kw)
        except httpx.HTTPError as e:
            raise TikTokError(f"Apify did not answer: {e}") from e
        if r.status_code >= 400:
            raise TikTokError(f"Apify answered {r.status_code}: {r.text[:200]}")
        return r.json()

    run = call("POST", f"{APIFY}/acts/{config.APIFY_ACTOR}/runs",
               json=apify_input(q, -(-n * 13 // 10), country))["data"]
    deadline = time.monotonic() + max_wait_s
    while run.get("status") in ("READY", "RUNNING"):
        if time.monotonic() > deadline:
            try:
                call("POST", f"{APIFY}/actor-runs/{run['id']}/abort")
            except TikTokError:
                pass
            raise TikTokError(f"Apify run still running after {max_wait_s / 60:.0f} minutes; aborted it")
        time.sleep(poll_s)
        # waitForFinish: Apify holds the answer up to 60 s, so this rarely loops
        run = call("GET", f"{APIFY}/actor-runs/{run['id']}", params={"waitForFinish": 60})["data"]
    if run.get("status") != "SUCCEEDED":
        raise TikTokError(f"Apify run ended {run.get('status')}")
    items = call("GET", f"{APIFY}/datasets/{run['defaultDatasetId']}/items", params={"clean": "true"})
    if not isinstance(items, list):
        raise TikTokError("Apify answered something that is not a list of videos")
    videos = [v for v in (normalise(i) for i in items if isinstance(i, dict) and not is_ai_music(i)) if v]
    seen: set[str] = set()
    return [v for v in videos if not (v.id in seen or seen.add(v.id))][:n]


def _get(client: httpx.Client, url: str, dst: Path) -> bool:
    try:
        r = client.get(url, follow_redirects=True, timeout=60)
    except httpx.HTTPError:
        return False
    if r.status_code >= 400 or not r.content:
        return False
    dst.write_bytes(r.content)
    return True


def download(v: TikTokVideo, folder: Path, *, client: httpx.Client | None = None) -> TikTokVideo:
    """MP4 and cover into `folder`; a dead link leaves that field None."""
    client = client or httpx.Client()
    folder.mkdir(parents=True, exist_ok=True)
    mp4 = cover = None
    if v.video_src and _get(client, v.video_src, folder / f"{v.id}.mp4"):
        mp4 = f"{v.id}.mp4"
    if v.cover_src and _get(client, v.cover_src, folder / f"{v.id}.jpg"):
        cover = f"{v.id}.jpg"
    return v.model_copy(update={"mp4": mp4, "cover": cover})
