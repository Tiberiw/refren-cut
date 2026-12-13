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
          look="punchy", vocal_peaks=(), durs=None, colors=None, hats=None):
    plan = ClipPlan(why="w", part="chorus", start=start, length=length, style=style, prefer_tags=list(prefer_tags),
                    reason="r", tiktok_caption="c")
    return build_project(job_id="j1", clip_id="c1", plan=plan, song=song, words=_words(), shots=shots,
                         footage_durations=durs or DURS, vocal_peaks=list(vocal_peaks), caption_style=None,
                         pack=pack, look=look, seed=seed, ai_pick=False, colors=colors, hats=hats or [])


def test_cuts_on_the_8th_grid_and_clip_starts_on_a_downbeat(song, shots):
    p = build(song, shots)
    grid = _grid(song, p.song_start)
    assert all(_on(s.clip_t, grid) for s in p.shots[1:])
    assert p.song_start in song.downbeats


def test_shots_contiguous_and_fill_clip(song, shots):
    p = build(song, shots)
    assert p.shots[0].clip_t == 0
    for a, b in zip(p.shots, p.shots[1:]):
        assert abs(a.clip_t + a.length - b.clip_t) < 1e-6
    assert abs(p.shots[-1].clip_t + p.shots[-1].length - p.length) < 1e-6


def _grid(song, start):
    b = song.beats
    return sorted([x - start for x in b] + [(x + y) / 2 - start for x, y in zip(b, b[1:])])


def _on(t, grid, tol=1e-3):
    return min(abs(t - g) for g in grid) < tol


@pytest.mark.parametrize("style", ["calm", "normal", "hype"])
def test_cuts_on_the_8th_grid_fast_and_never_under_min_cut(song, style):
    cuts = cut_times(song, 48.32, 72.32, style, song.sections)
    grid = _grid(song, 48.32)
    gaps = [b - a for a, b in zip([0.0] + cuts, cuts + [24.0])]
    assert all(_on(c, grid) for c in cuts)
    assert min(gaps) >= LIMITS["min_cut"] - 1e-6
    assert sum(gaps) / len(gaps) <= 1.0  # fast pace (120 BPM test song: a beat is 0.5 s)
    chorus = [g for c, g in zip([0.0] + cuts, gaps) if c < 16.0]  # chorus 48.32-64.32
    verse = [g for c, g in zip([0.0] + cuts, gaps) if c >= 16.0]
    assert sum(chorus) / len(chorus) < sum(verse) / len(verse)


def test_cuts_follow_sung_syllables(song):
    from project import cut_plan
    start = 48.32
    syll = [start + x for x in (0.75, 1.75, 2.25, 3.25, 4.75, 5.25, 6.75, 7.75)]  # off-beat 8ths
    cuts = [t for t, _ in cut_plan(song, start, start + 10, "normal", song.sections, onsets=syll)]
    hit = sum(1 for x in syll if any(abs((x - start) - c) < 0.03 for c in cuts))
    assert hit >= 0.7 * len(syll), (cuts, syll)


def test_cuts_follow_hi_hats(song):
    from project import cut_plan
    start = 48.32
    hats = [(start + x, 1.0) for x in (0.75, 1.25, 2.75, 3.75, 4.25, 5.75, 6.25, 7.25)]
    cuts = [t for t, _ in cut_plan(song, start, start + 10, "normal", song.sections, hats=hats)]
    hit = sum(1 for x, _ in hats if any(abs((x - start) - c) < 0.03 for c in cuts))
    assert hit >= 0.7 * len(hats), (cuts, hats)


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


def test_opener_is_one_of_the_5_best_shots_whatever_its_tags(song):
    shots, durs = _roll(10, 10)
    for k, sh in enumerate(shots):
        sh.score = 0.5 + k / 50  # o19 best, then o18 ...
    top5 = {f"proxies/o{k}.mp4" for k in range(15, 20)}
    openers = {build(song, shots, durs=durs, seed=seed, prefer_tags=["artist_face"]).shots[0].footage
               for seed in range(12)}
    assert openers <= top5 and len(openers) >= 2


def test_crop_follows_subject(song, shots):
    assert all(s.crop_x == 0.4 and s.crop_y == 0.5 for s in build(song, shots).shots)


def test_one_effect_per_beat(song, shots):
    """A cut carries at most one hit: an effect on a cut only when that cut has no transition."""
    for pack in ("punch", "flash", "cinematic", "minimal"):
        p = build(song, shots, pack=pack, vocal_peaks=[50.32, 52.4, 55.0])
        ts = [round(e.t, 3) for e in p.effects if e.type != "build_zoom"]
        assert len(ts) == len(set(ts))
        with_transition = {round(s.clip_t, 3) for s in p.shots if s.transition_in != "none"}
        assert not with_transition & set(ts)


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
    assert p.caption_style.font == "DM Serif Display"  # the cinematic draft's own caption look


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


def test_validate_snaps_cuts_to_the_8th_grid(song, shots):
    p = build(song, shots)
    p.shots[1].clip_t += 0.1
    p.shots[0].length += 0.1
    fixed = validate_project(p, song)
    grid = _grid(song, p.song_start)
    assert all(_on(s.clip_t, grid, 1e-6) for s in fixed.shots)


def test_validate_valid_project_unchanged(song, shots):
    p = build(song, shots)
    assert validate_project(p, song) == p


def test_beat_effects_rare(song, shots):
    """Don't overuse effects: snare hits at most once every 4 bars, only in the flash pack."""
    p = build(song, shots, pack="flash", style="hype")
    hits = [e.t for e in p.effects if e.type in ("punch_in", "flash", "whip")]
    bars = [max(i for i, d in enumerate(p.markers.downbeats) if d <= t + 1e-6) for t in hits]
    assert hits and all(b - a >= 4 for a, b in zip(bars, bars[1:]))
    for pack in ("punch", "cinematic", "minimal"):
        assert not [e for e in build(song, shots, pack=pack).effects if e.type in ("punch_in", "flash", "whip")]


@pytest.mark.parametrize("pack", ["punch", "flash", "cinematic", "minimal"])
def test_no_bounce(song, shots, pack):
    p = build(song, shots, pack=pack, vocal_peaks=[50.32, 52.4, 55.0])
    assert all(s.punch == 0 for s in p.shots)
    assert not [e for e in p.effects if e.type == "punch_in"]


@pytest.mark.parametrize("pack,transitions", [("punch", {"zoom"}), ("flash", {"flash", "whip"}),
                                               ("minimal", set())])
def test_transitions_on_every_other_downbeat_cut(song, shots, pack, transitions):
    p = build(song, shots, pack=pack)
    downs = [s for s in p.shots[1:] if any(abs(s.clip_t - d) < 1e-3 for d in p.markers.downbeats)]
    others = [s for s in p.shots[1:] if s not in downs]
    assert len(downs) >= 6
    assert all(s.transition_in == "none" for s in others)
    with_t = [s.transition_in for s in downs]
    if transitions:
        assert set(with_t[0::2]) <= transitions and set(with_t[1::2]) == {"none"}
    else:
        assert set(with_t) == {"none"}


@pytest.mark.parametrize("pack,shake", [("punch", True), ("flash", True), ("cinematic", False), ("minimal", False)])
def test_shake_on_syllable_cuts_at_most_once_per_bar(song, shots, pack, shake):
    p = build(song, shots, pack=pack)
    shakes = [e.t for e in p.effects if e.type == "shake"]
    assert bool(shakes) == shake
    words = [w.start for l in p.captions for w in l.words]
    cuts = [s.clip_t for s in p.shots]
    for t in shakes:
        assert any(abs(t - c) < 1e-3 for c in cuts)
        assert any(abs(t - w) < 0.15 for w in words)
    bars = [max(i for i, d in enumerate(p.markers.downbeats) if d <= t + 1e-6) for t in shakes]
    assert len(bars) == len(set(bars))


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


@pytest.mark.parametrize("pack", ["punch", "flash"])
def test_hits_at_least_one_beat_apart(song, shots, pack):
    """Rule: one hit per beat. Transitions, beat effects and shakes never land within one beat of each other.
    The test song is 120 BPM: one beat = 0.5 s."""
    peaks = [48.32 + x for x in (2.25, 3.0, 5.8, 7.0, 9.1)]  # some just after a cut, some free
    p = build(song, shots, pack=pack, vocal_peaks=peaks)
    hits = sorted([e.t for e in p.effects if e.type != "build_zoom"]
                  + [s.clip_t for s in p.shots if s.transition_in != "none"])
    gaps = [round(b - a, 3) for a, b in zip(hits, hits[1:])]
    assert min(gaps) >= 0.5 - 1e-3, gaps


def test_dark_or_blurry_only_when_clean_files_run_out(song):
    shots, durs = _roll(0, 60)  # more clean files than shots
    shots.append(Shot(id="dark-0", footage="dark.mp4", start=0.0, end=20.0, score=0.95, tags=["stage", "dark"]))
    durs["dark.mp4"] = 20.0
    p = build(song, shots, durs=durs)
    assert not any(s.footage == "proxies/dark.mp4" for s in p.shots)


# ---------- camera roll (label feedback, 12 Dec) ----------

def _roll(n_people: int, n_other: int, seconds: float = 20.0, score: float = 0.7) -> tuple[list[Shot], dict]:
    out, durs = [], {}
    for k in range(n_people + n_other):
        f = f"p{k}.mp4" if k < n_people else f"o{k}.mp4"
        tags = ["artist_face", "crowd"] if k < n_people else ["wide"]
        out.append(Shot(id=f"{f[:-4]}-0", footage=f, start=0.0, end=seconds, score=score, subject_x=0.5, tags=tags))
        durs[f] = seconds
    return out, durs


def test_people_have_no_priority(song):
    shots, durs = _roll(25, 25)
    p = build(song, shots, style="hype", prefer_tags=["artist_face", "crowd"], durs=durs)
    other = sum(1 for s in p.shots if "/o" in s.footage)
    assert other >= len(p.shots) // 3, [s.footage for s in p.shots]


def test_every_file_once_before_any_repeats(song):
    shots, durs = _roll(25, 25)
    p = build(song, shots, durs=durs)  # ~32 fast shots, 50 files
    files = [s.footage for s in p.shots]
    assert len(files) == len(set(files))


def _repeat_seconds(p) -> float:
    seen, total = set(), 0.0
    for s in p.shots:
        if s.footage in seen:
            total += s.length
        seen.add(s.footage)
    return total


def test_repeats_add_up_to_at_most_2s_when_footage_allows(song):
    n = len(build(song, _roll(20, 20)[0], durs=_roll(20, 20)[1]).shots)
    shots, durs = _roll(n - 1, 0)  # one file short: one repeat, at most one bar
    p = build(song, shots, durs=durs)
    assert _repeat_seconds(p) <= 2.0 + 1e-6


def test_repeated_file_pieces_are_spread_like_a_time_skip(song):
    shots, durs = _roll(1, 1, seconds=20.0)  # 2 files, 15 slots: 7-8 pieces of 2 s from each 20 s file
    p = build(song, shots, durs=durs)
    for f in {s.footage for s in p.shots}:
        in_order = [s.footage_start for s in p.shots if s.footage == f]
        # the first pieces jump across the file (start, end, middle) instead of running on
        assert max(in_order[:3]) - min(in_order[:3]) >= 8.0, in_order
        pieces = sorted((s.footage_start, s.footage_start + s.length * s.speed) for s in p.shots if s.footage == f)
        assert all(a[1] <= b[0] + 1e-6 for a, b in zip(pieces, pieces[1:]))  # no moment twice


def test_next_shot_matches_the_previous_shots_colours(song):
    shots, durs = _roll(0, 6)
    shots[0].score = 0.9  # opener
    green, red, blue = (120.0, 80.0, 90.0), (90.0, 110.0, 200.0), (60.0, 200.0, 110.0)
    def flat(c):
        return [[t * 0.5, list(c)] for t in range(41)]
    # two files of each colour: whatever the opener, the next shot has its colour
    colors = {"o0.mp4": flat(green), "o1.mp4": flat(red), "o2.mp4": flat(blue), "o3.mp4": flat(green),
              "o4.mp4": flat(red), "o5.mp4": flat(blue)}
    for seed in range(6):
        p = build(song, shots, durs=durs, colors=colors, seed=seed)
        first, second = p.shots[0].footage[8:], p.shots[1].footage[8:]
        assert colors[first][0][1] == colors[second][0][1], (seed, first, second)


def test_clips_of_a_job_show_different_footage(song):
    """The 4 clips of a job have different seeds: they must not repeat the same shot sequence."""
    shots, durs = _roll(40, 40)
    for k, sh in enumerate(shots):
        sh.score = 0.6 + (k % 5) / 20
    a = build(song, shots, durs=durs, seed=1)
    b = build(song, shots, durs=durs, seed=2)
    shared = {s.footage for s in a.shots} & {s.footage for s in b.shots}
    assert len(shared) <= len(a.shots) * 0.7
    assert [s.footage for s in a.shots] != [s.footage for s in b.shots]


# ---------- caption looks per draft (label feedback, 12 Dec) ----------

def test_each_draft_gets_its_own_caption_look(song, shots):
    from models import CaptionStyle
    looks = [build(song, shots, pack=pk).caption_style for pk in ("punch", "flash", "cinematic", "minimal")]
    assert len({l.font for l in looks}) == 4 and len({l.highlight for l in looks}) == 4
    assert all(l.highlight != CaptionStyle().highlight for l in looks)  # no hard-coded yellow
    assert {l.text_case for l in looks} == {"upper", "lower"}  # some drafts all CAPS, others all lowercase
    assert len({l.size_scale for l in looks}) == 4


def test_the_default_style_counts_as_no_choice(song, shots):
    from models import CaptionStyle
    plan = ClipPlan(why="w", part="chorus", start=48.32, length=30, style="normal", prefer_tags=[], reason="r",
                    tiktok_caption="c")
    p = build_project(job_id="j1", clip_id="c1", plan=plan, song=song, words=_words(), shots=shots,
                      footage_durations=DURS, vocal_peaks=[], caption_style=CaptionStyle(), pack="flash",
                      look="cold", seed=1, ai_pick=False, colors={}, hats=[])
    assert p.caption_style.font != CaptionStyle().font


def test_a_style_the_user_picked_is_kept(song, shots):
    from models import CaptionStyle
    mine = CaptionStyle(font="Lobster", highlight="#123456", text="#FFFFFF", outline="#000000")
    plan = ClipPlan(why="w", part="chorus", start=48.32, length=30, style="normal", prefer_tags=[], reason="r",
                    tiktok_caption="c")
    p = build_project(job_id="j1", clip_id="c1", plan=plan, song=song, words=_words(), shots=shots,
                      footage_durations=DURS, vocal_peaks=[], caption_style=mine, pack="flash",
                      look="cold", seed=1, ai_pick=False, colors={}, hats=[])
    assert p.caption_style.font == "Lobster" and p.caption_style.highlight == "#123456"


def test_shots_come_in_short_themed_runs(song):
    """Judge feedback: a random jump every cut feels disjointed. Related shots come 2-3 in a row, never more."""
    themes = {"concert": ["stage", "crowd"], "people": ["selfie", "dancing"], "places": ["wide"]}
    shots, durs = [], {}
    for k in range(60):
        name = list(themes)[k % 3]
        f = f"{name}{k}.mp4"
        shots.append(Shot(id=f"{f[:-4]}-0", footage=f, start=0.0, end=20.0, score=0.7, subject_x=0.5,
                          tags=themes[name]))
        durs[f] = 20.0
    p = build(song, shots, durs=durs, colors={})
    kinds = [s.footage.split("/")[1].rstrip("0123456789.mp4") for s in p.shots]
    runs, n = [], 1
    for a, b in zip(kinds, kinds[1:]):
        if a == b:
            n += 1
        else:
            runs.append(n)
            n = 1
    runs.append(n)
    assert max(runs) <= 3, kinds
    assert sum(1 for r in runs if r >= 2) >= len(runs) * 0.6, kinds


def test_underlit_footage_is_avoided_like_dark_tagged(song):
    """Judge feedback 'underlit': footage whose colour samples are very dark counts as dark even untagged."""
    shots, durs = _roll(0, 60)
    shots.append(Shot(id="night-0", footage="night.mp4", start=0.0, end=20.0, score=0.99, tags=["wide"]))
    durs["night.mp4"] = 20.0
    colors = {s.footage: [[t * 0.5, [120.0, 128.0, 128.0]] for t in range(41)] for s in shots}
    colors["night.mp4"] = [[t * 0.5, [18.0, 128.0, 128.0]] for t in range(41)]
    p = build(song, shots, durs=durs, colors=colors)
    assert not any(s.footage == "proxies/night.mp4" for s in p.shots)


# ---------- music visualizer (tasks/visualizer.md) ----------

def test_no_footage_builds_a_visualizer(song):
    p = build(song, [], durs={})
    assert p.shots == [] and p.visual is not None and p.visual.mode == "visualizer"
    assert p.visual.style in ("A", "B", "C", "D", "E") and 0 <= p.visual.rain <= 1
    assert p.captions  # the lyrics are the picture


# ---------- slow collage / lyric overlay (tasks/visualizer.md) ----------

def _few(n_files: int, seconds: float) -> tuple[list[Shot], dict]:
    shots, durs = [], {}
    for k in range(n_files):
        f = f"few{k}.mp4"
        shots.append(Shot(id=f"few{k}-0", footage=f, start=0.0, end=seconds, score=0.7, subject_x=0.4 + k / 20,
                          tags=["wide"]))
        durs[f] = seconds
    return shots, durs


def test_under_50s_of_footage_makes_a_slow_collage(song):
    shots, durs = _few(3, 8.0)  # 24 s of footage for a 30 s clip
    p = build(song, shots, durs=durs)
    assert p.visual is not None and p.visual.mode == "collage"
    assert abs(sum(s.length for s in p.shots) - p.length) < 1e-6
    assert all(0.5 - 1e-9 <= s.speed <= 1.0 for s in p.shots) and any(s.speed < 1 for s in p.shots)
    assert [s.transition_in for s in p.shots[1:]] == ["fade"] * (len(p.shots) - 1)
    assert p.shots[0].transition_in == "none" and all(s.punch == 0 for s in p.shots) and p.effects == []


def test_collage_uses_every_clip_evenly_and_never_twice_in_a_row(song):
    shots, durs = _few(4, 6.0)
    p = build(song, shots, durs=durs)
    uses = {f: sum(1 for s in p.shots if s.footage == f"proxies/{f}") for f in durs}
    assert min(uses.values()) >= 1 and max(uses.values()) - min(uses.values()) <= 1
    files = [s.footage for s in p.shots]
    assert all(a != b for a, b in zip(files, files[1:]))


def test_collage_cuts_are_slow_and_on_downbeats(song):
    shots, durs = _few(3, 8.0)
    p = build(song, shots, durs=durs)
    bar = 4 * 60 / song.bpm
    assert all(s.length >= 2 * bar - 1e-6 for s in p.shots[:-1])
    assert all(any(abs(s.clip_t - d) < 1e-3 for d in p.markers.downbeats) for s in p.shots)


def test_collage_spreads_a_clips_pieces_and_stays_inside_the_file(song):
    from project import FADE_S
    shots, durs = _few(1, 20.0)
    p = build(song, shots, durs=durs)
    starts = [s.footage_start for s in p.shots]
    assert len(set(round(x, 2) for x in starts)) == len(starts)  # a time skip each time, not the same moment
    assert all(s.footage_start + (s.length + FADE_S) * s.speed <= 20.0 + 1e-6 for s in p.shots[:-1])


def test_40s_or_more_of_footage_is_the_normal_edit_with_the_lyric_overlay(song, shots):
    p = build(song, shots)  # 2 × 180 s of footage
    assert p.visual is not None and p.visual.mode == "overlay" and (p.width, p.height) == (1080, 1920)
    assert not any(s.transition_in == "fade" for s in p.shots)
    assert len(p.shots) > 15  # the fast beat-cut edit


def test_20_to_40s_of_footage_is_a_collage_in_9_16(song):
    shots, durs = _few(5, 7.0)  # 35 s
    p = build(song, shots, durs=durs)
    assert p.visual.mode == "collage" and (p.width, p.height) == (1080, 1920)
    shots, durs = _few(5, 9.0)  # 45 s: enough for the normal edit
    assert build(song, shots, durs=durs).visual.mode == "overlay"


def test_under_20s_of_footage_is_a_generated_16_9_visualizer_without_the_clips(song):
    shots, durs = _few(2, 8.0)  # 16 s
    p = build(song, shots, durs=durs)
    assert p.visual.mode == "visualizer" and p.shots == []
    assert (p.width, p.height) == (1920, 1080)


def test_no_footage_is_16_9(song):
    p = build(song, [], durs={})
    assert (p.width, p.height) == (1920, 1080) and p.visual.mode == "visualizer"


def test_collage_order_changes_every_pass(song):
    """Judge: 'repeating the exact same sequence of shots in the second half'. Each pass is reshuffled."""
    shots, durs = _few(4, 6.0)
    p = build(song, shots, durs=durs)
    files = [s.footage for s in p.shots]
    passes = [files[i:i + 4] for i in range(0, len(files) - len(files) % 4, 4)]
    assert len(passes) >= 2 and passes[0] != passes[1]
    assert all(a != b for a, b in zip(files, files[1:]))


# ---------- TikTok trend versions ----------

def test_trend_pace_cuts_on_beats_at_the_winners_pace(song):
    from project import cut_plan
    start = 48.32
    cuts = [t for t, _ in cut_plan(song, start, start + 24, "normal", song.sections,
                                   onsets=[w.start for w in _words()], target_s=2.0)]
    gaps = [b - a for a, b in zip([0.0] + cuts, cuts + [24.0])]
    beats = [b - start for b in song.beats]
    assert all(_on(c, beats) for c in cuts)                  # on beats, not 8th notes
    assert 1.6 <= sum(gaps) / len(gaps) <= 2.4
    assert min(gaps) >= LIMITS["min_cut"] - 1e-6


def test_a_trend_plan_cuts_slower_than_our_style(song, shots):
    from models import TrendEdit
    ours = build(song, shots, length=24)
    plan = ClipPlan(why="w", part="chorus", start=48.32, length=24, style="normal", reason="r", tiktok_caption="c",
                    trend=TrendEdit(cut_every_s=2.0, length=24))
    trend = build_project(job_id="j1", clip_id="c4", plan=plan, song=song, words=_words(), shots=shots,
                          footage_durations=DURS, vocal_peaks=[], caption_style=None, pack="punch", look="punchy",
                          seed=4, ai_pick=True, hats=[])
    assert len(trend.shots) < len(ours.shots) / 2


# ---------- length is a maximum ----------

@pytest.mark.parametrize("start,length", [(48.9, 29), (16.32, 31), (100.0, 25), (0.32, 40), (150.0, 30), (48.32, 29.5)])
def test_the_length_is_a_maximum_never_exceeded(song, start, length):
    s, e = fit_window(song, start, length)
    assert e - s <= length + 1e-6 and e - s >= 20 - 1e-6 and e in song.downbeats


def test_the_clip_ends_where_a_section_ends_near_the_limit(song):
    s, e = fit_window(song, 96.32, 34)      # chorus 96.32, bridge ends 128.32 (32 s in)
    assert (s, e) == (96.32, 128.32)


# ---------- generated visualizer variants (docs/superpowers/specs/2026-12-13-visualizer-variants-design.md) ----------

def test_the_4_generated_drafts_are_spread_across_the_tree(song):
    """Tree (13 Dec): object (colour | mono | cd) x accent (neon | off-white script) x weather (rain lens | dry)."""
    vis = [build(song, [], durs={}, seed=s).visual for s in (1, 2, 3, 4)]
    assert {v.object for v in vis} == {"colour", "mono", "cd"}
    assert [v.accent_style for v in vis].count("neon") == 2 and [v.accent_style for v in vis].count("plain") == 2
    assert len({(v.object, v.accent_style, v.weather) for v in vis}) == 4
    neons = [v.neon for v in vis if v.accent_style == "neon"]
    assert all(n and n.startswith("#") for n in neons) and len(set(neons)) == 2
    assert [v.weather for v in vis].count("rain") == 2 and [v.weather for v in vis].count("dry") == 2  # refraction rain
    # job 1c8544a3 feedback: black & white + off-white + dry was too flat (6.3); the mono draft always gets rain or neon
    assert all(not (v.object == "mono" and v.accent_style == "plain" and v.weather == "dry") for v in vis)


def test_footage_modes_keep_their_lyric_styles(song, shots):
    p = build(song, shots)
    assert p.visual.mode == "overlay" and p.visual.typography is None and p.visual.object is None
