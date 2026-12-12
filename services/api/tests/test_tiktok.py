import json

import httpx
import pytest

import config
import tiktok
from models import TikTokVideo


def item(i: int, views: int = 50_000, **kw) -> dict:
    d = {
        "id": f"7{i:03d}", "webVideoUrl": f"https://www.tiktok.com/@a{i}/video/7{i:03d}",
        "authorMeta": {"name": f"a{i}"}, "text": f"refren #muzicaromaneasca #fyp {i}",
        "hashtags": [{"name": "muzicaromaneasca"}, {"name": "fyp"}],
        "playCount": views, "diggCount": 900, "shareCount": 40, "commentCount": 12, "collectCount": 30,
        "videoMeta": {"duration": 17, "coverUrl": f"https://p16.example/{i}.jpg"},
        "musicMeta": {"musicName": "Și scuze", "musicAuthor": "X"},
        "createTimeISO": "2026-12-01T10:00:00.000Z",
        "mediaUrls": [f"https://api.apify.com/v2/key-value-stores/s/records/video-{i}.mp4"],
    }
    d.update(kw)
    return d


def apify(items, *, statuses=("RUNNING", "SUCCEEDED"), seen=None, start=None):
    """A fake Apify: start a run, report its status poll by poll, then serve the dataset."""
    seen = {} if seen is None else seen
    polls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        path = req.url.path
        if req.method == "POST" and path.endswith("/runs"):
            seen["auth"], seen["url"] = req.headers["authorization"], str(req.url)
            seen["body"] = json.loads(req.content)
            return start or httpx.Response(201, json={"data": {"id": "r1", "status": "READY",
                                                              "defaultDatasetId": "d1"}})
        if path.endswith("/actor-runs/r1"):
            st = statuses[min(polls["n"], len(statuses) - 1)]
            polls["n"] += 1
            return httpx.Response(200, json={"data": {"id": "r1", "status": st, "defaultDatasetId": "d1"}})
        if path.endswith("/actor-runs/r1/abort"):
            seen["aborted"] = True
            return httpx.Response(200, json={"data": {}})
        if path.endswith("/datasets/d1/items"):
            return httpx.Response(200, json=items)
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    client.polls = polls
    return client


def test_parse_query_splits_hashtags_profiles_sounds_and_words():
    q = "#muzicaromaneasca @artist https://www.tiktok.com/music/x-123 muzică nouă"
    assert tiktok.parse_query(q) == {
        "hashtags": ["muzicaromaneasca"],
        "profiles": ["artist"],
        "musicURLs": ["https://www.tiktok.com/music/x-123"],
        "searchQueries": ["muzică nouă"],
    }


def test_apify_input_downloads_videos_and_covers_in_romania():
    inp = tiktok.apify_input("#a #b", 50)
    assert inp["hashtags"] == ["a", "b"]
    assert inp["shouldDownloadVideos"] is True and inp["shouldDownloadCovers"] is True
    assert inp["proxyCountryCode"] == "RO"
    assert inp["resultsPerPage"] == 25          # 50 videos split over 2 sources


def test_fetch_starts_a_run_waits_for_it_and_normalises(monkeypatch):
    monkeypatch.setattr(config, "APIFY_TOKEN", "tok")
    seen = {}
    client = apify([item(1), item(2, views=0), {"nothing": 1}], seen=seen,
                   statuses=("READY", "RUNNING", "SUCCEEDED"))
    videos = tiktok.fetch("#muzicaromaneasca", 10, client=client, poll_s=0)
    assert seen["auth"] == "Bearer tok"
    assert seen["url"].endswith(f"/acts/{config.APIFY_ACTOR}/runs")
    assert seen["body"]["hashtags"] == ["muzicaromaneasca"]
    assert client.polls["n"] == 3
    assert [v.id for v in videos] == ["7001"]   # no views / no id dropped
    v = videos[0]
    assert (v.views, v.shares, v.saves, v.likes, v.comments) == (50_000, 40, 30, 900, 12)
    assert v.author == "a1" and v.duration == 17 and v.sound == "Și scuze — X"
    assert v.hashtags == ["muzicaromaneasca", "fyp"]
    assert v.video_src.endswith("video-1.mp4") and v.cover_src == "https://p16.example/1.jpg"


def test_a_failed_run_is_readable(monkeypatch):
    monkeypatch.setattr(config, "APIFY_TOKEN", "tok")
    with pytest.raises(tiktok.TikTokError, match="TIMED-OUT"):
        tiktok.fetch("#a", 5, client=apify([], statuses=("RUNNING", "TIMED-OUT")), poll_s=0)


def test_a_run_past_the_limit_is_aborted(monkeypatch):
    monkeypatch.setattr(config, "APIFY_TOKEN", "tok")
    seen = {}
    with pytest.raises(tiktok.TikTokError, match="still running"):
        tiktok.fetch("#a", 5, client=apify([], statuses=("RUNNING",), seen=seen), poll_s=0, max_wait_s=0)
    assert seen.get("aborted")


def test_fetch_without_token_says_so(monkeypatch):
    monkeypatch.setattr(config, "APIFY_TOKEN", "")
    with pytest.raises(tiktok.TikTokError, match="APIFY_TOKEN is missing in .env"):
        tiktok.fetch("#a", 5)


def test_fetch_http_error_is_readable(monkeypatch):
    monkeypatch.setattr(config, "APIFY_TOKEN", "tok")
    client = apify([], start=httpx.Response(402, text="no credit"))
    with pytest.raises(tiktok.TikTokError, match="402"):
        tiktok.fetch("#a", 5, client=client, poll_s=0)


def test_download_writes_files_and_survives_a_dead_link(tmp_path):
    def handler(req):
        if req.url.path.endswith(".mp4"):
            return httpx.Response(403)
        return httpx.Response(200, content=b"jpg")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    v = tiktok.normalise(item(1))
    got = tiktok.download(v, tmp_path, client=client)
    assert got.mp4 is None
    assert got.cover == "7001.jpg" and (tmp_path / "7001.jpg").read_bytes() == b"jpg"


def test_normalise_reads_counts_from_stats_shape_too():
    raw = item(3)
    for k in ("playCount", "shareCount", "collectCount", "diggCount", "commentCount"):
        raw.pop(k)
    raw["stats"] = {"playCount": 2000, "shareCount": 5, "collectCount": "7", "diggCount": 9, "commentCount": 1}
    v = tiktok.normalise(raw)
    assert isinstance(v, TikTokVideo) and (v.views, v.shares, v.saves) == (2000, 5, 7)


def test_fetch_drops_ai_music(monkeypatch):
    monkeypatch.setattr(config, "APIFY_TOKEN", "tok")
    items = [item(1), item(2, isAiGenerated=True),
             item(3, hashtags=[{"name": "yonykmusic"}, {"name": "romania"}]),
             item(4, text="piesă nouă făcută cu Suno #muzica"), item(5)]
    assert [v.id for v in tiktok.fetch("#a", 10, client=apify(items), poll_s=0)] == ["7001", "7005"]


def test_fetch_asks_for_extra_videos_to_make_up_for_the_dropped_ones(monkeypatch):
    monkeypatch.setattr(config, "APIFY_TOKEN", "tok")
    seen = {}
    tiktok.fetch("#a", 50, client=apify([], seen=seen), poll_s=0)
    assert seen["body"]["resultsPerPage"] == 65
