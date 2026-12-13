"""Chat ops applied to a project: clamped values, beat-safe shot swaps, one bad op never blocks the others."""

import json

import pytest

import chat_ops
import edits
from models import ChatOp, Moment, Project, Shot, SongAnalysis
from packs import LOOKS
from test_edits import FakeServices


def op(name, **kw) -> ChatOp:
    return ChatOp(clip="c1", op=name, **kw)


@pytest.fixture
def base(sample_project_dict) -> dict:
    """An 8 s clip of four 2 s slots from files a, b, a, c, and a shot pool with tags."""
    d = json.loads(json.dumps(sample_project_dict))
    d.update(length=8.0, pack="punch", look="punchy")
    files = ["a", "b", "a", "c"]
    refs = ["a1", "b1", "a2", "c1"]
    d["shots"] = [dict(d["shots"][0], id=f"s{i + 1}", shot_ref=refs[i], clip_t=2.0 * i, length=2.0,
                       footage=f"proxies/{files[i]}.mp4", footage_start=0.0, footage_duration=30.0,
                       speed=1.0, transition_in="none") for i in range(4)]
    return d


@pytest.fixture
def ctx() -> edits.Context:
    shots = [
        Shot(id="a1", footage="a.mp4", start=0, end=5, score=0.9, tags=["vlog"]),
        Shot(id="b1", footage="b.mp4", start=0, end=5, score=0.3, tags=["selfie"]),
        Shot(id="a2", footage="a.mp4", start=10, end=15, score=0.5, tags=["vlog"]),
        Shot(id="c1", footage="c.mp4", start=0, end=5, score=0.6, tags=["wide"]),
        Shot(id="d1", footage="d.mp4", start=2, end=8, score=0.8, subject_x=0.3, tags=["crowd", "stage"]),
        Shot(id="d2", footage="d.mp4", start=20, end=21, score=0.95, tags=["crowd"]),   # too short for 2 s
        Shot(id="e1", footage="e.mp4", start=0, end=6, score=0.7, tags=["crowd"]),
        Shot(id="f1", footage="f.mp4", start=0, end=9, score=0.99, tags=["crowd", "dark"]),
        Shot(id="g1", footage="a.mp4", start=40, end=50, score=0.85, tags=["nature"]),
    ]
    song = SongAnalysis(bpm=120, duration=200, beats=[i * 0.5 for i in range(400)],
                        beat_positions=[i % 4 + 1 for i in range(400)], downbeats=[i * 2.0 for i in range(100)])
    return edits.Context(song=song, words=[], shots=shots,
                         moments=[Moment(start=98.4, part="chorus", lyric="x", energy=0.9)], vocal_peaks=[],
                         footage_durations={f"{x}.mp4": 60.0 for x in "abcdefg"})


def run(base, ctx, ops, sample_project_dict=None):
    fake = FakeServices(base)
    return chat_ops.apply_ops(fake, ctx, Project.model_validate(base), ops), fake


def test_look_and_adjust_clamp(base, ctx):
    (p, applied, failed), _ = run(base, ctx, [op("set_look", value="warm"), op("adjust", key="temperature", value="5")])
    assert p.look == "warm"
    assert p.adjustment.temperature == 1.0
    assert p.adjustment.grain == LOOKS["warm"].grain
    assert len(applied) == 2 and failed == []


def test_toggle_effect_and_fade_clamp(base, ctx):
    (p, applied, failed), _ = run(base, ctx, [op("toggle_effect", key="shake", value="false"),
                                              op("set_fade", key="out", value="9")])
    assert p.effects_enabled["shake"] is False
    assert p.audio.fade_out == 1.5
    assert failed == []


def test_transition_at_nearest_cut_and_all_cuts(base, ctx):
    (p, _, failed), _ = run(base, ctx, [op("set_transition", at=2.3, value="flash")])
    assert [s.transition_in for s in p.shots] == ["none", "flash", "none", "none"]
    (p, _, failed), _ = run(base, ctx, [op("set_transition", at=0.1, value="whip")])
    assert [s.transition_in for s in p.shots] == ["none", "whip", "none", "none"]  # shot 1 has no cut
    (p, _, failed), _ = run(base, ctx, [op("set_transition", value="zoom")])
    assert [s.transition_in for s in p.shots] == ["none", "zoom", "zoom", "zoom"]
    assert failed == []


def test_swap_at_time_picks_best_unused_long_enough_shot_from_another_file(base, ctx):
    (p, applied, failed), _ = run(base, ctx, [op("swap_shot", at=4.5, tags=["crowd"])])
    s3 = p.shots[2]
    # d2 is too short, f1 is dark (not asked for): d1 is the best usable crowd shot
    assert s3.shot_ref == "d1" and s3.footage == "proxies/d.mp4" and s3.footage_start == 2
    assert s3.crop_x == 0.3 and s3.clip_t == 4.0 and s3.length == 2.0 and s3.id == "s3"
    assert s3.footage_duration == 60.0
    assert failed == [] and "0:04" in applied[0]


def test_swap_without_tags_never_puts_the_same_file_next_to_itself(base, ctx):
    (p, _, _), _ = run(base, ctx, [op("swap_shot", at=2.5)])
    # best unused: g1 (a.mp4) but slot 2 sits between two a.mp4 shots → next best d1
    assert p.shots[1].shot_ref == "d1"


def test_swap_more_of_tag_replaces_weakest_and_keeps_hook(base, ctx):
    (p, applied, failed), _ = run(base, ctx, [op("swap_shot", tags=["crowd"], count=2)])
    refs = [s.shot_ref for s in p.shots]
    assert refs[0] == "a1"                       # the hook stays
    assert refs[1] in ("d1", "e1") and refs[2] in ("d1", "e1")  # b1 (0.3) and a2 (0.5) were the weakest
    assert refs[3] == "c1"
    assert len(set(refs)) == 4


def test_swap_avoid_tags(base, ctx):
    (p, _, failed), _ = run(base, ctx, [op("swap_shot", avoid_tags=["selfie"])])
    assert p.shots[1].shot_ref != "b1" and failed == []


def test_swap_fails_cleanly_when_no_candidate_or_no_cuts(base, ctx):
    (p, applied, failed), _ = run(base, ctx, [op("swap_shot", at=1, tags=["unicorn"]), op("set_look", value="cold")])
    assert p.shots[0].shot_ref == "a1" and p.look == "cold"
    assert len(failed) == 1 and failed[0].startswith("swap_shot")
    base["shots"] = []
    (p, applied, failed), _ = run(base, ctx, [op("swap_shot", at=1), op("set_transition", value="flash")])
    assert len(failed) == 2 and "no footage cuts" in failed[0]


def test_bad_op_fails_alone(base, ctx):
    (p, applied, failed), _ = run(base, ctx, [op("set_look", value="neon"), op("adjust", key="contrast", value="x"),
                                              op("set_caption_style", key="font", value="Comic Sans"),
                                              op("set_caption_style", key="highlight", value="#FF2D95")])
    assert p.look == "punchy" and p.caption_style.highlight == "#FF2D95"
    assert len(failed) == 3 and len(applied) == 1


def test_rebuild_ops_run_first(base, ctx):
    (p, applied, failed), fake = run(base, ctx, [op("set_look", value="film"), op("set_style", value="calm")])
    assert fake.built and fake.built[-1]["plan"].style == "calm"
    assert p.style == "calm" and p.look == "film"   # the look op was applied to the rebuilt clip
    assert applied[0].startswith("style")


def test_set_pack_and_move_moment(base, ctx):
    (p, applied, failed), fake = run(base, ctx, [op("set_pack", value="minimal"), op("move_moment", value="97")])
    assert p.pack == "minimal" and p.song_start == 98.4 and failed == []


def test_tiktok_caption_normalises_cedilla(base, ctx):
    (p, _, _), _ = run(base, ctx, [op("set_tiktok_caption", value="  Ţine-mă şi nu-mi da drumul #fyp ")])
    assert p.meta.tiktok_caption == "Ține-mă și nu-mi da drumul #fyp"


def test_swap_prefers_files_the_clip_does_not_use_yet(base, ctx):
    """editing-rules: every file is used once before any file is used again."""
    ctx.shots.append(Shot(id="h1", footage="c.mp4", start=20, end=30, score=0.97, tags=["crowd"]))
    (p, _, _), _ = run(base, ctx, [op("swap_shot", at=2.5, tags=["crowd"])])
    assert p.shots[1].shot_ref == "d1"   # h1 scores higher but c.mp4 is already in the clip
