import json

import benchmark
from llm import LlmError
from models import TikTokVideo, TrendBrief, VideoEdit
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


def test_distil_names_the_differences_with_both_values():
    vids, edits = _scan()
    b = benchmark.distil("#muzicaromaneasca", "RO", vids, edits, cover)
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
