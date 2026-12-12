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
          look="punchy", vocal_peaks=(), durs=None, colors=None):
    plan = ClipPlan(why="w", part="chorus", start=start, length=length, style=style, prefer_tags=list(prefer_tags),
                    reason="r", tiktok_caption="c")
    return build_project(job_id="j1", clip_id="c1", plan=plan, song=song, words=_words(), shots=shots,
                         footage_durations=durs or DURS, vocal_peaks=list(vocal_peaks), caption_style=None,
                         pack=pack, look=look, seed=seed, ai_pick=False, colors=colors)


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


@pytest.mark.parametrize("style", ["calm", "normal", "hype"])
def test_one_bar_then_a_double_cut_bar(song, style):
    # 120 BPM: one bar = 2 s. Bar 1: one shot. Bar 2: cuts on beats 3 and 4 too (2, 1, 1 beats). Repeat.
    cuts = cut_times(song, 48.32, 72.32, style, song.sections)
    gaps = [round(b - a, 2) for a, b in zip([0.0] + cuts, cuts + [24.0])]
    assert gaps == [2.0, 1.0, 0.5, 0.5] * 6


def test_no_double_cut_when_beats_are_too_fast():
    from models import SongAnalysis
    beat = 0.3  # 200 BPM: a one-beat shot would be under min_cut
    beats = [round(i * beat, 6) for i in range(200)]
    song = SongAnalysis(bpm=200, beats=beats, downbeats=beats[::4], beat_positions=[i % 4 + 1 for i in range(200)],
                        sections=[], duration=60.0)
    cuts = cut_times(song, 0.0, 24.0, "normal", [])
    gaps = [round(b - a, 2) for a, b in zip([0.0] + cuts, cuts)]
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


def test_beat_effects_rare(song, shots):
    """Don't overuse effects: snare hits at most once every 4 bars, only in the flash pack."""
    p = build(song, shots, pack="flash", style="hype")
    hits = [e.t for e in p.effects if e.type in ("punch_in", "flash", "whip")]
    bar = 4 * 60 / song.bpm
    assert hits and all(b - a >= 4 * bar - 1e-6 for a, b in zip(hits, hits[1:]))
    for pack in ("punch", "cinematic", "minimal"):
        assert not [e for e in build(song, shots, pack=pack).effects if e.type in ("punch_in", "flash", "whip")]


@pytest.mark.parametrize("pack", ["punch", "flash", "cinematic", "minimal"])
def test_no_bounce(song, shots, pack):
    p = build(song, shots, pack=pack, vocal_peaks=[50.32, 52.4, 55.0])
    assert all(s.punch == 0 for s in p.shots)
    assert not [e for e in p.effects if e.type == "punch_in"]


def _double_bar_cuts(p):
    """(beat-3 cut, beat-4 cut) shot indices of each double-cut bar: the two one-beat shots."""
    beat = 60 / 120
    out = []
    for i in range(1, len(p.shots) - 1):
        if abs(p.shots[i].length - beat) < 1e-3 and abs(p.shots[i + 1].length - beat) < 1e-3:
            out.append((i, i + 1))
    return out


@pytest.mark.parametrize("pack,shake,transitions", [("punch", True, {"zoom"}), ("flash", True, {"flash", "whip"}),
                                                    ("minimal", False, set())])
def test_double_bars_shake_on_beat_3_and_transition_on_beat_4(song, shots, pack, shake, transitions):
    p = build(song, shots, pack=pack)
    pairs = _double_bar_cuts(p)
    assert len(pairs) >= 5
    shakes = {round(e.t, 3) for e in p.effects if e.type == "shake"}
    for i3, i4 in pairs:
        assert (round(p.shots[i3].clip_t, 3) in shakes) == shake
        assert p.shots[i3].transition_in == "none"
    used = {p.shots[i4].transition_in for _, i4 in pairs}
    assert used == (transitions or {"none"})
    singles = [s for k, s in enumerate(p.shots[1:], 1) if all(k not in pr for pr in pairs)]
    assert all(s.transition_in == "none" for s in singles)


def test_cinematic_transition_on_every_other_double_bar(song, shots):
    p = build(song, shots, pack="cinematic")
    t = [p.shots[i4].transition_in for _, i4 in _double_bar_cuts(p)]
    assert t[0::2] == ["zoom"] * len(t[0::2]) and set(t[1::2]) == {"none"}
    assert not [e for e in p.effects if e.type == "shake"]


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
    shots, durs = _roll(0, 30)  # 30 clean files for 24 shots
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
    shots, durs = _roll(10, 10)
    p = build(song, shots, style="hype", prefer_tags=["artist_face", "crowd"], durs=durs)
    other = sum(1 for s in p.shots if "/o" in s.footage)
    assert other >= len(p.shots) // 3, [s.footage for s in p.shots]


def test_every_file_once_before_any_repeats(song):
    shots, durs = _roll(15, 15)
    p = build(song, shots, durs=durs)  # 24 shots (one-bar and double-cut bars), 30 files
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
    shots, durs = _roll(20, 20)
    for k, sh in enumerate(shots):
        sh.score = 0.6 + (k % 5) / 20
    a = build(song, shots, durs=durs, seed=1)
    b = build(song, shots, durs=durs, seed=2)
    shared = {s.footage for s in a.shots} & {s.footage for s in b.shots}
    assert len(shared) <= len(a.shots) * 0.7
    assert [s.footage for s in a.shots] != [s.footage for s in b.shots]
