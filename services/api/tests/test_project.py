import json
from pathlib import Path

import pytest

from analysis.song import parse_allin1
from config import LIMITS
from models import ClipPlan, Project, Shot, WordTiming
from project import build_project, cut_times, fit_window, validate_project

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def song():
    return parse_allin1(json.loads((FIXTURES / "allin1.json").read_text(encoding="utf-8")), duration=180.0)


@pytest.fixture
def shots() -> list[Shot]:
    """Two 3-minute files cut into 4 s shots; a few artist close-ups score highest."""
    out = []
    for f in ("concert.mp4", "studio.mp4"):
        for i in range(45):
            tags = ["artist_face"] if (f == "studio.mp4" and i % 9 == 0) else (["crowd"] if i % 3 == 0 else ["wide"])
            score = 0.5 + (i % 7) / 20 + (0.2 if "artist_face" in tags else 0)
            out.append(Shot(id=f"{f[:-4]}-{i}", footage=f, start=i * 4.0, end=i * 4.0 + 4.0,
                            score=round(min(score, 1.0), 3), subject_x=0.4, tags=tags))
    return out


DURS = {"concert.mp4": 180.0, "studio.mp4": 180.0}


def _words():
    ws = []
    for i, t in enumerate([48.6, 52.0, 56.0, 60.0]):
        for j, w in enumerate(["Ține-mă", "aproape", "în", "noapte"]):
            ws.append(WordTiming(w=w, start=t + j * 0.5, end=t + j * 0.5 + 0.4, line=i))
    return ws


def build(song, shots=None, *, style="normal", start=48.32, length=30, prefer_tags=(), seed=3, pack="punch",
          look="punchy", vocal_peaks=(), durs=None):
    plan = ClipPlan(why="w", part="chorus", start=start, length=length, style=style, prefer_tags=list(prefer_tags),
                    reason="r", tiktok_caption="c")
    return build_project(job_id="j1", clip_id="c1", plan=plan, song=song, words=_words(), shots=shots,
                         footage_durations=durs or DURS, vocal_peaks=list(vocal_peaks), caption_style=None,
                         pack=pack, look=look, seed=seed, ai_pick=False)


def test_cuts_on_beats(song, shots):
    p = build(song, shots)
    assert all(min(abs(s.clip_t - b) for b in p.markers.beats) < 1e-3 for s in p.shots[1:])
    assert p.song_start in song.downbeats


def test_shots_contiguous_and_fill_clip(song, shots):
    p = build(song, shots)
    assert p.shots[0].clip_t == 0
    for a, b in zip(p.shots, p.shots[1:]):
        assert abs(a.clip_t + a.length - b.clip_t) < 1e-6
    assert abs(p.shots[-1].clip_t + p.shots[-1].length - p.length) < 1e-6


def test_hype_cuts_faster_in_chorus(song, shots):
    assert len(build(song, shots, style="hype").shots) > len(build(song, shots, style="normal").shots) \
        > len(build(song, shots, style="calm").shots)


def test_cut_rhythm_rules(song):
    # chorus 48.32–64.32, then verse; normal = 1 bar (2 s) in chorus, 2 bars (4 s) elsewhere
    cuts = cut_times(song, 48.32, 72.32, "normal", song.sections)
    gaps = [round(b - a, 2) for a, b in zip([0.0] + cuts, cuts + [24.0])]
    assert gaps[:8] == [2.0] * 8 and set(gaps[8:]) == {4.0}
    assert min(gaps) >= LIMITS["min_cut"]


def test_no_shot_held_longer_than_2_bars(song, shots):
    bar = 4 * 60 / song.bpm
    assert all(s.length <= LIMITS["max_shot_bars"] * bar + 1e-6 for s in build(song, shots, style="calm").shots)


def test_no_shot_reused_within_clip(song, shots):
    p = build(song, shots)
    assert len({s.shot_ref for s in p.shots}) == len(p.shots)


def _tiny(seconds: float) -> list[Shot]:
    return [Shot(id=f"tiny-{i}", footage="tiny.mp4", start=i * seconds / 5, end=(i + 1) * seconds / 5, score=0.6)
            for i in range(5)]


def _repeated_seconds(p) -> float:
    spans = sorted((s.footage_start, s.footage_start + s.length * s.speed) for s in p.shots)
    return sum(max(0.0, a[1] - b[0]) for a, b in zip(spans, spans[1:]))


@pytest.mark.parametrize("style", ["calm", "normal", "hype"])
def test_tiny_footage_never_crashes_and_barely_repeats(song, style):
    # 20 s of footage for a 40 s clip: exactly enough at 0.5×, no slack at all
    p = build(song, _tiny(20.0), style=style, length=40, durs={"tiny.mp4": 20.0})
    assert p.shots and len({s.shot_ref for s in p.shots}) == len(p.shots) and all(s.speed >= 0.5 for s in p.shots)
    assert all(s.footage_start + s.length * s.speed <= 20.0 + 1e-6 for s in p.shots)  # never past the file end
    assert _repeated_seconds(p) <= 2.0 + 1e-6  # was up to 7.5 s of the same moment before
    starts = [round(s.footage_start, 3) for s in p.shots]
    assert len(starts) == len(set(starts))  # the fallback spreads, never the same start twice


@pytest.mark.parametrize("style", ["calm", "normal", "hype"])
def test_short_footage_with_some_slack_never_repeats(song, style):
    p = build(song, _tiny(32.0), style=style, length=40, durs={"tiny.mp4": 32.0})
    assert _repeated_seconds(p) < 1e-6
    assert all(0.5 <= s.speed <= 1.0 for s in p.shots)


def test_fit_window_moves_start_back_near_song_end(song):
    s, e = fit_window(song, song.duration - 10, 40)
    assert e <= song.duration and e - s >= 20 and s in song.downbeats


def test_fit_window_snaps_to_downbeats(song):
    s, e = fit_window(song, 48.9, 30)
    assert s == 48.32 and e in song.downbeats and abs((e - s) - 30) <= 2.0


def test_first_shot_is_strongest_preferred(song, shots):
    best = max((s for s in shots if "artist_face" in s.tags), key=lambda s: s.score)
    assert build(song, shots, prefer_tags=["artist_face"]).shots[0].shot_ref == best.id


def test_crop_follows_subject(song, shots):
    assert all(s.crop_x == 0.4 and s.crop_y == 0.5 for s in build(song, shots).shots)


def test_one_effect_per_beat(song, shots):
    for pack in ("punch", "flash", "cinematic", "minimal"):
        p = build(song, shots, pack=pack, vocal_peaks=[50.32, 52.4, 55.0])
        ts = [round(e.t, 3) for e in p.effects if e.type != "build_zoom"]
        assert len(ts) == len(set(ts))
        cuts = {round(s.clip_t, 3) for s in p.shots}
        assert not cuts & set(ts)


def test_effects_inside_limits_and_clip(song, shots):
    p = build(song, shots, pack="punch", start=40.32, vocal_peaks=[50.32])
    assert any(e.type == "build_zoom" for e in p.effects)  # chorus at 48.32 is inside the clip
    for e in p.effects:
        lo, hi = LIMITS["effect_duration"][e.type]
        assert lo - 1e-9 <= e.duration <= hi + 1e-9 and 0 <= e.t and e.t + e.duration <= p.length + 1e-6


def test_minimal_pack_has_no_beat_effects(song, shots):
    assert [e for e in build(song, shots, pack="minimal").effects if e.type in ("flash", "whip", "punch_in")] == []


def test_no_slowdown_on_lip_sync_shots(song):
    faces = [Shot(id=f"f-{i}", footage="f.mp4", start=i * 1.0, end=i * 1.0 + 1.0, score=0.9, tags=["artist_face"])
             for i in range(6)]
    longs = [Shot(id=f"w-{i}", footage="w.mp4", start=i * 8.0, end=i * 8.0 + 8.0, score=0.4, tags=["wide"])
             for i in range(10)]
    p = build(song, faces + longs, durs={"f.mp4": 6.0, "w.mp4": 80.0})
    assert all(s.speed == 1.0 for s in p.shots if s.shot_ref.startswith("f-"))


def test_captions_and_markers_in_clip_time(song, shots):
    p = build(song, shots)
    assert p.captions and p.captions[0].words[0].w == "Ține-mă"
    assert abs(p.captions[0].words[0].start - (48.6 - p.song_start)) < 1e-6
    assert p.markers.downbeats[0] == 0 and all(0 <= b <= p.length for b in p.markers.beats)
    assert p.markers.kicks and p.markers.snares and p.markers.sections[0].label == "chorus"


def test_project_meta_and_look(song, shots):
    p = build(song, shots, pack="cinematic", look="film")
    assert p.pack == "cinematic" and p.look == "film" and p.meta.edited_by == "ai" and p.adjustment.grain > 0
    assert p.audio.src == "song.wav" and p.shots[0].footage.startswith("proxies/")
    assert p.caption_style.font == "Poppins ExtraBold"


def test_fades_random_but_seeded(song, shots):
    assert build(song, shots, seed=1).audio == build(song, shots, seed=1).audio
    fades = {(build(song, shots, seed=s).audio.fade_in, build(song, shots, seed=s).audio.fade_out) for s in range(20)}
    assert len(fades) > 1


def test_validate_clamps_speed_and_punch(sample_project_dict):
    project = Project.model_validate(sample_project_dict)
    bad = project.model_copy(deep=True)
    bad.shots[0].speed, bad.shots[0].punch = 5, 0.5
    p = validate_project(bad)
    assert p.shots[0].speed == 2.0 and p.shots[0].punch == 0.15


def test_validate_keeps_footage_inside_file(sample_project_dict):
    project = Project.model_validate(sample_project_dict)
    project.shots[1].footage_start = 9.5
    p = validate_project(project)
    s = p.shots[1]
    assert s.footage_start + s.length * s.speed <= s.footage_duration + 1e-6


def test_validate_makes_shots_contiguous_and_drops_outside_effects(sample_project_dict):
    project = Project.model_validate(sample_project_dict)
    project.shots[1].clip_t = 2.3
    project.effects[0].t = 9.0
    p = validate_project(project)
    assert p.shots[1].clip_t == p.shots[0].length and abs(p.shots[-1].clip_t + p.shots[-1].length - p.length) < 1e-6
    assert all(e.t < p.length for e in p.effects)


def test_validate_snaps_cuts_to_beats(song, shots):
    p = build(song, shots)
    p.shots[1].clip_t += 0.2
    p.shots[0].length += 0.2
    fixed = validate_project(p, song)
    beats = [b - p.song_start for b in song.beats]
    assert all(min(abs(s.clip_t - b) for b in beats) < 1e-6 for s in fixed.shots)


def test_validate_valid_project_unchanged(song, shots):
    p = build(song, shots)
    assert validate_project(p, song) == p


def test_beat_effects_at_most_once_per_bar(song, shots):
    """Anti-goal: effects on every beat. Snare hits land at most once per bar."""
    for pack in ("punch", "flash"):
        p = build(song, shots, pack=pack, style="hype")
        hits = [e.t for e in p.effects if e.type in ("punch_in", "flash", "whip")]
        bars = [max(i for i, d in enumerate(p.markers.downbeats) if d <= t + 1e-6) for t in hits]
        assert hits and len(bars) == len(set(bars))


def test_not_every_cut_has_a_transition(song, shots):
    for pack in ("punch", "flash"):
        p = build(song, shots, pack=pack)
        assert any(s.transition_in == "none" for s in p.shots[1:])


def test_length_is_clean(song, shots):
    p = build(song, shots, start=44.32)
    assert p.length == round(p.length, 6)


@pytest.mark.parametrize("pack", ["punch", "flash", "cinematic", "minimal"])
def test_one_hit_per_cut_punch_or_transition_never_both(song, shots, pack):
    p = build(song, shots, style="hype", pack=pack)
    assert all(s.punch == 0 for s in p.shots if s.transition_in != "none")


def _one_strong_file_shots() -> list[Shot]:
    """One concert file scores higher than everything else everywhere (the real job's failure mode)."""
    out = []
    for f, score in (("hero.mp4", 0.9), ("b.mp4", 0.6), ("c.mp4", 0.55), ("d.mp4", 0.5)):
        for i in range(40):
            out.append(Shot(id=f"{f[:-4]}-{i}", footage=f, start=i * 4.0, end=i * 4.0 + 4.0, score=score,
                            subject_x=0.5, tags=["stage"]))
    return out


DURS4 = {f: 160.0 for f in ("hero.mp4", "b.mp4", "c.mp4", "d.mp4")}


@pytest.mark.parametrize("style", ["calm", "normal", "hype"])
def test_same_file_never_back_to_back(song, style):
    p = build(song, _one_strong_file_shots(), style=style, durs=DURS4)
    files = [s.footage for s in p.shots]
    assert all(a != b for a, b in zip(files, files[1:])), files


def test_one_file_does_not_take_over_the_clip(song):
    p = build(song, _one_strong_file_shots(), style="hype", durs=DURS4)
    hero = sum(1 for s in p.shots if s.footage == "proxies/hero.mp4")
    assert hero <= len(p.shots) / 2 + 1


def test_best_shot_still_opens_the_clip(song):
    p = build(song, _one_strong_file_shots(), style="hype", durs=DURS4)
    assert p.shots[0].footage == "proxies/hero.mp4"


@pytest.mark.parametrize("pack", ["punch", "flash"])
def test_hits_at_least_one_beat_apart(song, shots, pack):
    """Rule: one hit per beat. Cuts (punch-in or transition), beat effects and shakes never land within
    one beat of each other. The test song is 120 BPM: one beat = 0.5 s; cuts every 2 s from 48.32."""
    peaks = [48.32 + x for x in (2.25, 3.0, 5.8, 7.0, 9.1)]  # some just after a cut, some free
    p = build(song, shots, pack=pack, vocal_peaks=peaks)
    hits = sorted([e.t for e in p.effects if e.type != "build_zoom"] + [s.clip_t for s in p.shots])
    gaps = [round(b - a, 3) for a, b in zip(hits, hits[1:])]
    assert min(gaps) >= 0.5 - 1e-3, gaps
    assert any(e.type == "shake" for e in p.effects)  # free peaks still get their shake


def _mixed_shots() -> list[Shot]:
    """Concert files (stage) and vlog files; one dark concert file scores high; vlog scores a bit higher."""
    out = []
    spec = [("hero.mp4", 0.9, ["stage", "artist_face"]), ("dark.mp4", 0.8, ["stage", "dark"]),
            ("c2.mp4", 0.6, ["stage", "crowd"]), ("c3.mp4", 0.6, ["crowd"]),
            ("v1.mp4", 0.65, ["vlog", "artist_face"]), ("v2.mp4", 0.65, ["selfie"])]
    for f, score, tags in spec:
        for i in range(40):
            out.append(Shot(id=f"{f[:-4]}-{i}", footage=f, start=i * 4.0, end=i * 4.0 + 4.0, score=score,
                            subject_x=0.5, tags=tags))
    return out


DURS6 = {f: 160.0 for f in ("hero.mp4", "dark.mp4", "c2.mp4", "c3.mp4", "v1.mp4", "v2.mp4")}


def test_dark_or_blurry_only_when_nothing_else_fits(song):
    p = build(song, _mixed_shots(), style="hype", durs=DURS6)
    assert not any(s.footage == "proxies/dark.mp4" for s in p.shots)


def test_clip_stays_with_the_opening_shots_kind(song):
    """The opener is a concert shot: concert files win over slightly better-scored vlog files."""
    p = build(song, _mixed_shots(), style="hype", durs=DURS6)
    vlog = sum(1 for s in p.shots if s.footage in ("proxies/v1.mp4", "proxies/v2.mp4"))
    assert vlog <= len(p.shots) // 4, [s.footage for s in p.shots]
