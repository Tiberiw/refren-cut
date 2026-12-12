import json

import benchmark
from llm import LlmError
from models import Measures, TikTokVideo, TrendBrief, VideoEdit
from fakes import FakeLlm


def video(i: int, *, views=10_000, shares=10, saves=10, duration=15.0, tags=("muzicaromaneasca",), mp4=True):
    return TikTokVideo(id=f"v{i}", url=f"https://t/{i}", author=f"a{i}", views=views, shares=shares, saves=saves,
                       duration=duration, hashtags=list(tags), mp4=f"v{i}.mp4" if mp4 else None,
                       cover=f"v{i}.jpg")


def edit(index=1, *, part="verse", hook_s=2.0, cuts=8, words=6.0, karaoke=False, text_hook=False, face=False,
         fmt="story"):
    return VideoEdit(index=index, hook_s=hook_s, part=part, cuts=cuts, caption_words=words, karaoke=karaoke,
                     text_hook=text_hook, face_first_2s=face, format=fmt)


def watch_answer(n: int, start: int = 1) -> str:
    return json.dumps({"videos": [edit(i).model_dump() for i in range(start, start + n)]})


# ---------- watch ----------

def test_watch_sends_10_videos_per_request_and_maps_answers_by_index(tmp_path):
    vids = [video(i) for i in range(12)]
    llm = FakeLlm([watch_answer(10), watch_answer(2)])
    got = benchmark.watch(llm, vids, tmp_path, tmp_path / "debug", workers=1)
    assert sorted(len(f) for f in llm.files) == [2, 10]
    assert set(got) == {v.id for v in vids}
    assert llm.files[0][0] == tmp_path / "v0.mp4"


def test_watch_skips_only_the_failed_batch_and_videos_without_mp4(tmp_path):
    vids = [video(i) for i in range(11)] + [video(99, mp4=False)]
    llm = FakeLlm([LlmError("down"), LlmError("down"), watch_answer(1)])
    got = benchmark.watch(llm, vids, tmp_path, tmp_path / "debug", workers=1)
    assert set(got) == {"v10"}


def test_watch_ignores_answers_with_unknown_indexes(tmp_path):
    llm = FakeLlm([json.dumps({"videos": [edit(1).model_dump(), edit(7).model_dump()]})])
    got = benchmark.watch(llm, [video(0), video(1)], tmp_path, tmp_path / "debug", workers=1)
    assert set(got) == {"v0"}


# ---------- distil ----------

def _scan(n=20):
    """Top 4 by engagement open on the chorus, cut fast, show a face; the rest don't."""
    vids, edits = [], {}
    for i in range(n):
        win = i < 4
        v = video(i, views=10_000, shares=500 - i * 10 if win else 5, saves=300 if win else 5,
                  duration=12.0 if win else 30.0, tags=("muzicaromaneasca", "fyp", "popromanesc" if win else "x"))
        vids.append(v)
        edits[v.id] = edit(part="chorus" if win else "verse", hook_s=0.5 if win else 3.0, cuts=24 if win else 10,
                           face=win, fmt="camera_roll" if win else "story")
    return vids, edits


def cover(v):
    return f"/benchmark/k/files/{v.cover}"


def test_engagement_is_shares_plus_saves_over_views():
    assert benchmark.engagement(video(1, views=1000, shares=30, saves=20)) == 0.05


def _measures(vids, n_win=4):
    return {v.id: Measures(duration=v.duration, cuts=0, cuts_per_s=2.0 if i < n_win else 0.3,
                           on_beat=0.9 if i < n_win else 0.3, hook_s=0.5 if i < n_win else 3.0)
            for i, v in enumerate(vids)}


def test_distil_names_the_differences_with_both_values():
    vids, edits = _scan()
    b = benchmark.distil("#muzicaromaneasca", "RO", vids, edits, cover, measures=_measures(vids))
    assert isinstance(b, TrendBrief) and b.n_videos == 20 and b.n_watched == 20
    texts = {r.text: r for r in b.rules}
    assert 3 <= len(b.rules) <= 8
    hook = texts["Open on the chorus, hook or drop"]
    assert (hook.winners, hook.others) == ("100%", "0%")
    pace = texts["Cuts per second"]
    assert (pace.winners, pace.others) == ("2.0", "0.3")
    assert [t.url for t in b.top] == ["https://t/0", "https://t/1", "https://t/2"]
    assert b.top[0].cover_url == "/benchmark/k/files/v0.jpg"


def test_distil_hashtags_come_from_winners_without_generic_ones():
    vids, edits = _scan()
    b = benchmark.distil("q", "RO", vids, edits, cover)
    assert b.hashtags[:2] == ["#muzicaromaneasca", "#popromanesc"]
    assert "#fyp" not in b.hashtags and "#x" not in b.hashtags


def test_distil_drops_videos_under_1000_views():
    vids, edits = _scan()
    vids.append(video(50, views=999, shares=999, saves=999))
    b = benchmark.distil("q", "RO", vids, edits, cover)
    assert b.n_videos == 20 and "https://t/50" not in [t.url for t in b.top]


def test_distil_compares_halves_under_10_videos():
    vids, edits = _scan(n=6)       # 4 winners of 6: halves = top 3 vs bottom 3
    b = benchmark.distil("q", "RO", vids, edits, cover)
    hook = {r.text: r for r in b.rules}["Open on the chorus, hook or drop"]
    assert (hook.winners, hook.others) == ("100%", "33%")


def test_distil_without_watched_videos_still_makes_a_brief_from_lengths():
    vids, _ = _scan()
    b = benchmark.distil("q", "RO", vids, {}, cover)
    assert b.n_watched == 0
    assert [r.text for r in b.rules] == ["Video length (s)"]


def test_brief_text_lists_rules_and_hashtags():
    vids, edits = _scan()
    text = benchmark.brief_text(benchmark.distil("#muzicaromaneasca", "RO", vids, edits, cover))
    assert "20 top TikToks" in text and "Open on the chorus, hook or drop: winners 100%, others 0%" in text
    assert "#popromanesc" in text


def test_brief_text_without_a_benchmark():
    assert benchmark.brief_text(None) == "No TikTok benchmark for this job."


# ---------- scans + cache ----------

import threading
import time

import pytest

import config


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUT", tmp_path / "out")
    benchmark.reset()
    yield tmp_path / "out"
    benchmark.reset()


class FakeScan:
    def __init__(self, n=12, fail=None, gate: threading.Event | None = None):
        self.n, self.fail, self.gate, self.fetches = n, fail, gate, 0

    def __call__(self):
        return benchmark.ScanServices(fetch=self.fetch, download=self.download,
                                      llm=FakeLlm([watch_answer(10), watch_answer(2)] * 3))

    def fetch(self, query, n, country):
        self.fetches += 1
        if self.gate:
            self.gate.wait(5)
        if self.fail:
            raise self.fail
        vids, _ = _scan(self.n)
        return [v.model_copy(update={"mp4": None, "cover": None, "video_src": "u", "cover_src": "c"}) for v in vids]

    def download(self, v, folder):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{v.id}.mp4").write_bytes(b"mp4")
        return v.model_copy(update={"mp4": f"{v.id}.mp4", "cover": f"{v.id}.jpg"})


def finish(view, timeout=5):
    benchmark.wait(view.id, timeout)
    return benchmark.get(view.id)


def test_scan_runs_in_the_background_and_ends_with_a_brief(out):
    view = benchmark.start("#muzicaromaneasca  #popromanesc", "RO", services=FakeScan())
    assert view.status == "scanning" and view.query == "#muzicaromaneasca #popromanesc"
    done = finish(view)
    assert done.status == "done" and done.brief.n_videos == 12 and done.brief.n_watched == 12
    assert done.message == "Benchmarked against 12 TikToks"
    assert (out / "cache" / "benchmark" / view.id / "brief.json").is_file()
    assert done.brief.top[0].cover_url.endswith(f"/benchmark/{view.id}/files/videos/v0.jpg")


def test_fresh_cache_is_reused_and_force_scans_again(out):
    scan = FakeScan()
    first = finish(benchmark.start("#a", services=scan))
    benchmark.reset()                                  # e.g. an API restart: the brief is read from disk
    again = benchmark.start("#a", services=scan)
    assert again.status == "done" and again.id == first.id and scan.fetches == 1
    finish(benchmark.start("#a", force=True, services=scan))
    assert scan.fetches == 2


def test_the_same_query_while_scanning_returns_the_running_scan(out):
    gate = threading.Event()
    scan = FakeScan(gate=gate)
    a = benchmark.start("#a", services=scan)
    b = benchmark.start("#a", services=scan)
    gate.set()
    finish(a)
    assert a.id == b.id and scan.fetches == 1


def test_a_failed_fetch_ends_failed_with_the_message(out):
    view = benchmark.start("#a", services=FakeScan(fail=RuntimeError("APIFY_TOKEN is missing in .env")))
    got = finish(view)
    assert got.status == "failed" and got.message == "APIFY_TOKEN is missing in .env" and got.brief is None


def test_no_videos_ends_failed(out):
    got = finish(benchmark.start("#a", services=FakeScan(n=0)))
    assert got.status == "failed" and "no videos" in got.message


def test_wait_returns_none_on_timeout(out):
    gate = threading.Event()
    view = benchmark.start("#a", services=FakeScan(gate=gate))
    t0 = time.monotonic()
    assert benchmark.wait(view.id, 0.2) is None
    assert time.monotonic() - t0 < 2
    gate.set()
    assert benchmark.wait(view.id, 5) is not None


def test_an_empty_query_is_refused(out):
    with pytest.raises(ValueError):
        benchmark.start("   ", services=FakeScan())


def test_key_keeps_romanian_letters_and_ignores_spacing_and_case():
    assert benchmark.key("#Muzică  nouă", "ro") == benchmark.key("#muzică nouă", "RO")
    assert benchmark.key("#muzică", "RO") != benchmark.key("#muzica", "RO")


def test_watch_skips_videos_longer_than_2_minutes(tmp_path):
    llm = FakeLlm([watch_answer(1)])
    got = benchmark.watch(llm, [video(0, duration=266.0), video(1, duration=40.0)], tmp_path, tmp_path / "d",
                          workers=1)
    assert set(got) == {"v1"} and len(llm.files[0]) == 1


def test_distil_keeps_only_hashtags_at_least_2_winners_use():
    vids, edits = _scan()
    vids[0] = vids[0].model_copy(update={"hashtags": vids[0].hashtags + ["inna", "smiley"]})
    b = benchmark.distil("q", "RO", vids, edits, cover)
    assert "#inna" not in b.hashtags and "#smiley" not in b.hashtags
    assert "#popromanesc" in b.hashtags


def test_cut_pace_beats_and_hook_come_from_code_not_gemini():
    vids, edits = _scan()
    b = benchmark.distil("q", "RO", vids, edits, cover, measures=_measures(vids))
    rules = {r.text: r for r in b.rules}
    assert (rules["Cuts on a beat"].winners, rules["Cuts on a beat"].others) == ("90%", "30%")
    assert (rules["Seconds until the hook"].winners, rules["Seconds until the hook"].others) == ("0.5", "3.0")
    assert b.n_measured == 20
    assert b.profile == {"cuts_per_s": 2.0, "on_beat": 0.9, "hook_s": 0.5, "duration": 12.0}


def test_without_measurements_gemini_cut_counts_are_not_used():
    vids, edits = _scan()
    b = benchmark.distil("q", "RO", vids, edits, cover)
    assert "Cuts per second" not in {r.text for r in b.rules}
    assert b.n_measured == 0


def test_a_scan_measures_every_downloaded_video(out):
    scan = FakeScan()
    make = scan.__call__

    def with_measure():
        s = make()
        s.measure = lambda mp4: Measures(duration=15, cuts=10, cuts_per_s=0.66, on_beat=0.8, hook_s=0.4)
        return s

    got = finish(benchmark.start("#a", services=with_measure))
    assert got.brief.n_measured == 12


# ---------- trend versions ----------

PROFILE = {"cuts_per_s": 0.464, "on_beat": 0.3, "hook_s": 1.6, "duration": 24.9}


def _brief(profile=PROFILE):
    return TrendBrief(query="q", country="RO", scanned_at="t", n_videos=50, n_watched=47, profile=profile)


def test_trend_edit_takes_the_winners_pace_and_length():
    t = benchmark.trend_edit(_brief())
    assert t.cut_every_s == pytest.approx(2.16, abs=0.01) and t.length == 25


def test_trend_edit_stays_inside_the_limits():
    t = benchmark.trend_edit(_brief({"cuts_per_s": 0.05, "duration": 120.0}))
    assert t.cut_every_s == 4.0 and t.length == 50
    assert benchmark.trend_edit(_brief({})) is None and benchmark.trend_edit(None) is None


def test_trend_fit_counts_what_matches_the_winners():
    ours = Measures(duration=25.0, cuts=12, cuts_per_s=0.48, on_beat=1.0, hook_s=0.4)
    n, total, notes = benchmark.trend_fit(ours, PROFILE, part="chorus")
    assert (n, total) == (4, 4)
    assert "Cut pace: ours 0.5/s, winners 0.5/s" in notes[0]
    slow_long = Measures(duration=40.0, cuts=4, cuts_per_s=0.1, hook_s=6.0)
    assert benchmark.trend_fit(slow_long, PROFILE, part="verse")[:2] == (0, 4)


def test_no_format_rule_for_other():
    vids, edits = _scan()
    edits = {k: e.model_copy(update={"format": "other" if i < 4 else "story"}) for i, (k, e) in enumerate(edits.items())}
    b = benchmark.distil("q", "RO", vids, edits, cover)
    assert not any(r.text.startswith("Format") for r in b.rules)
