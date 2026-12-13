"""Build project.json from a plan, and validate any project (AI- or human-edited) against the limits.

All times inside a Project are clip time: clip_t = song_t - song_start.
"""

import bisect
import hashlib
import json
import math
import random
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import config

from analysis.markers import kicks_snares, snap
from captions import build_lines
from config import LIMITS
from models import (Audio, Visual, CaptionStyle, ClipPlan, Effect, EffectType, LookId, Markers, Meta, PackId, Project,
                    Section, Shot, ShotPlacement, SongAnalysis, Style, WordTiming)
from packs import CAPTION_LOOKS, LOOKS, PACKS, VISUAL_RAIN

EPS = 1e-6
LIP_SYNC_TAGS = {"artist_face", "closeup"}

# beats per shot: (in chorus, elsewhere). One bar everywhere, every style (label feedback, 12 Dec).
_RHYTHM: dict[Style, tuple[int, int]] = {"calm": (4, 4), "normal": (4, 4), "hype": (4, 4)}

_BEAT_FX: dict[EffectType, tuple[float, float]] = {  # (duration, intensity)
    "punch_in": (0.3, 0.6), "whip": (0.25, 0.6), "flash": (0.1, 0.5),
}
SHAKE_DURATION, SHAKE_INTENSITY = 0.2, 0.5
ONE_HIT_GAP = 0.12  # fallback when the clip has no beats: two hits closer than this count as the same beat
FILE_SHARE_PENALTY = 0.6  # when files must repeat: score lost at 100% of the clip so far from one file
BAD_TAGS = {"dark", "blurry"}
DARK_Y = 40.0  # mean luma (0-255) under this over a shot's piece = underlit, treated like a "dark" tag
REPEAT_MAX_S = 2.0  # seconds of a reel that may come from files already used (camera roll: show everything once)
BEAT_FX_EVERY_BARS = 4  # don't overuse effects: a snare hit at most once every 4 bars
# Ranking a candidate next shot (camera roll): colour closeness to the previous shot's last frame first,
# then something not shown yet, then quality. Units: Y/U/V distance (0-255 scale).
NOVEL_TAG_BONUS = 12.0  # per tag the clip hasn't shown yet
QUALITY_WEIGHT = 20.0  # per 1.0 of Gemini score
OPENER_POOL = 5  # the opener is one of the 5 best shots, rotated by the clip's seed, so a job's clips start differently
FILE_BIAS = 30.0  # a seeded preference per file (0..30), so a job's clips lean on different files
COLORS_VERSION = "2"
# Themed runs (judge feedback: a random jump every cut feels disjointed): 2-3 related shots in a row.
THEMES: list[tuple[str, set[str]]] = [
    ("concert", {"stage", "crowd"}),
    ("people", {"artist_face", "artist_full", "selfie", "closeup", "dancing"}),
    ("places", {"wide", "vlog", "backstage", "studio"}),
]
THEME_RUN = 3  # longest run of one theme
THEME_BONUS = 40.0  # colour-distance units: stay in the theme until the run is long enough, then leave it  # bump when media.color_samples changes


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _in_chorus(t: float, sections: list[Section]) -> bool:
    return any(s.label == "chorus" and s.start - EPS <= t < s.end - EPS for s in sections)


# ---------- timing ----------

CutKind = str  # "down" (on a downbeat), "syll" (on a sung syllable), "other"

# Pace: target shot length in beats (chorus, elsewhere), scaled by style. Fast (label feedback, 12 Dec).
_PACE: dict[Style, float] = {"calm": 1.1, "normal": 1.0, "hype": 0.9}
PACE_BEATS = (1.25, 2.0)
SYLLABLE_SCORE, HAT_SCORE, DOWNBEAT_SCORE, BEAT_SCORE = 1.0, 0.8, 0.6, 0.3
PACE_WEIGHT = 2.0  # score lost at 100% off the target shot length (squared: small drifts cost little)


def eighth_grid(beats: list[float]) -> list[float]:
    """Beats and the 8th notes between them: where cuts may land (hats and syllables are quantised here)."""
    mids = [(a + b) / 2 for a, b in zip(beats, beats[1:])]
    return sorted(beats + mids)


def cut_plan(song: SongAnalysis, start: float, end: float, style: Style, sections: list[Section],
             onsets: list[float] | None = None, hats: list[tuple[float, float]] | None = None,
             target_s: float | None = None) -> list[tuple[float, CutKind]]:
    """Interior cuts in clip time on the 8th-note grid, following sung syllables (`onsets`, song time) and
    hi-hats (`hats`: (time, strength)), plus downbeats. Fast pace, never shorter than min_cut.
    `target_s` (TikTok trend versions): shots of about this length, cuts on beats only (no 8th notes)."""
    beats = song.beats
    if not beats:
        return []
    min_cut = LIMITS["min_cut"]
    beat = sorted(b - a for a, b in zip(beats, beats[1:]))[len(beats) // 2] if len(beats) > 1 else 0.5
    bar = 4 * beat
    grid = [g for g in (beats if target_s else eighth_grid(beats)) if start + min_cut - EPS <= g <= end - min_cut + EPS]
    downs = song.downbeats
    syll = sorted(onsets or [])
    hat = sorted(hats or [])
    hat_t = [h[0] for h in hat]

    def near(xs: list[float], t: float, tol: float) -> int | None:
        i = bisect.bisect_left(xs, t - tol)
        return i if i < len(xs) and abs(xs[i] - t) <= tol else None

    def score(g: float) -> tuple[float, CutKind]:
        sc, kind = 0.0, "other"
        if near(downs, g, 0.02) is not None:
            sc += DOWNBEAT_SCORE
            kind = "down"
        elif near(beats, g, 0.02) is not None:
            sc += BEAT_SCORE
        if near(syll, g, 0.06) is not None:
            sc += SYLLABLE_SCORE
            if kind == "other":
                kind = "syll"
        k = near(hat_t, g, 0.04)
        if k is not None:
            sc += HAT_SCORE * hat[k][1]
        return sc, kind

    scored = [(g, *score(g)) for g in grid]
    cuts: list[tuple[float, CutKind]] = []
    last = start
    while True:
        chorus = _in_chorus(last, sections)
        target = max(min_cut, target_s or PACE_BEATS[0 if chorus else 1] * _PACE[style] * beat)
        hi = min(last + 2 * target, last + max(LIMITS["max_shot_bars"] * bar, 2 * target if target_s else 0))
        window = [c for c in scored if last + min_cut - EPS <= c[0] <= hi + EPS]
        if not window:
            break
        g, _, kind = max(window, key=lambda c: c[1] - PACE_WEIGHT * (((c[0] - last) - target) / target) ** 2)
        if end - g < min_cut - EPS:
            break
        # a syllable cut that is also on a downbeat stays "down"; record syllable-ness separately for shakes
        cuts.append((round(g - start, 6), kind if kind != "down" or near(syll, g, 0.06) is None else "down+syll"))
        last = g
    return cuts


def cut_times(song: SongAnalysis, start: float, end: float, style: Style, sections: list[Section]) -> list[float]:
    """Interior cut points in clip time (see cut_plan)."""
    return [t for t, _ in cut_plan(song, start, end, style, sections)]


SECTION_END_S = 8.0  # a section ending this close before the length limit ends the clip there


def fit_window(song: SongAnalysis, start: float, length: float) -> tuple[float, float]:
    """Start and end on downbeats, inside the song; `length` is a maximum. Too close to the end → start moves
    earlier by whole bars."""
    grid = song.downbeats or song.beats
    lo, hi = LIMITS["user_length"][0], LIMITS["ai_length"][1]
    length = _clamp(length, lo, hi)
    if not grid:
        s = _clamp(start, 0.0, max(0.0, song.duration - length))
        return s, min(song.duration, s + length)
    inside = [d for d in grid if d <= song.duration + EPS]
    last = inside[-1] if inside else grid[-1]
    s = snap(start, grid)
    if s + length > last + EPS:
        fits = [d for d in grid if d + length <= last + EPS]
        s = fits[-1] if fits else grid[0]
    # The length is a maximum (sections differ in length): end on the last downbeat at or before it,
    # or where a section ends in the last SECTION_END_S before it, so the clip ends cleanly with the part.
    after = [d for d in inside if d > s + EPS]
    fits = [d for d in after if lo - EPS <= d - s <= length + EPS]
    if not fits:
        longer = [d for d in after if d - s >= lo - EPS]
        return s, longer[0] if longer else min(song.duration, s + lo)
    ends = [snap(x.end, fits) for x in song.sections
            if max(lo, length - SECTION_END_S) - EPS <= x.end - s <= length + EPS]
    return s, max(ends) if ends else fits[-1]


# ---------- shot filling ----------

@dataclass
class _Pick:
    ref: str
    shot: Shot
    start: float
    speed: float
    length_used: float = 0.0  # seconds of footage the slot plays


class _Footage:
    """Free footage per file; a moment of footage is used at most once per clip."""

    def __init__(self, durations: dict[str, float]):
        self.dur = durations
        self.used: dict[str, list[tuple[float, float]]] = {}

    def free(self, file: str, a: float, b: float) -> tuple[float, float]:
        """Largest unused piece of [a, b] in `file`."""
        b = min(b, self.dur.get(file, b))
        pieces = [(max(0.0, a), b)]
        for ua, ub in self.used.get(file, []):
            nxt = []
            for pa, pb in pieces:
                if ub <= pa or ua >= pb:
                    nxt.append((pa, pb))
                else:
                    if ua > pa:
                        nxt.append((pa, ua))
                    if ub < pb:
                        nxt.append((ub, pb))
            pieces = nxt
        return max(pieces, key=lambda p: p[1] - p[0], default=(a, a))

    def use(self, file: str, a: float, b: float) -> None:
        self.used.setdefault(file, []).append((a, b))


Colors = dict[str, list]  # file -> [[t, [y, u, v]], ...] (media.color_samples), sorted by t


def _color_at(colors: Colors, file: str, t: float) -> tuple[float, float, float] | None:
    samples = colors.get(file)
    if not samples:
        return None
    i = bisect.bisect_left([x[0] for x in samples], t)
    near = [samples[j] for j in (i - 1, i) if 0 <= j < len(samples)]
    return tuple(min(near, key=lambda x: abs(x[0] - t))[1])  # type: ignore[return-value]


def _color_dist(a: tuple | None, b: tuple | None) -> float:
    return 0.0 if a is None or b is None else math.dist(a, b)


def _fill(slots: list[float], shots: list[Shot], durations: dict[str, float],
          colors: Colors | None = None, seed: int = 0) -> list[_Pick]:
    """Camera roll: every file once before any file repeats, repeats at most REPEAT_MAX_S per reel and spread
    over the file (a time skip), never the same file back to back, the next shot colour-matched to the last.
    People get no priority: the planner's tags are not used here, only quality (score, dark/blurry)."""
    colors = colors or {}
    rng = random.Random(seed)
    def _dark(s: Shot) -> bool:
        ys = [c[1][0] for c in colors.get(s.footage, []) if s.start - EPS <= c[0] <= s.end + EPS]
        return bool(set(s.tags) & BAD_TAGS) or (bool(ys) and sum(ys) / len(ys) < DARK_Y)

    clean = sorted((s for s in shots if not _dark(s)), key=lambda s: -s.score)
    top: list[Shot] = []
    for s in clean:
        if s.footage not in {t.footage for t in top}:
            top.append(s)
        if len(top) == OPENER_POOL:
            break
    opener = top[seed % len(top)].id if top else None
    bias = {f: rng.uniform(0.0, FILE_BIAS) for f in sorted({s.footage for s in shots})}
    pool = _Footage(durations)
    total = sum(max(0.0, min(s.end, durations.get(s.footage, s.end)) - s.start) for s in shots)
    need_total = sum(slots)
    # Short footage: slow every slowable shot by one factor, with 10% slack so leftover pieces too small
    # for a slot don't force a repeat at the end.
    factor = 1.0 if total >= need_total or not need_total else max(0.5, 0.9 * total / need_total)
    used_refs: set[str] = set()
    remainder_n: dict[str, int] = {}
    file_uses: dict[str, int] = {}
    shown_tags: set[str] = set()
    repeat_s = 0.0
    picks: list[_Pick] = []
    by_file: dict[str, list[Shot]] = {}
    for sh in shots:
        by_file.setdefault(sh.footage, []).append(sh)

    def can_slow(s: Shot) -> bool:
        return not (set(s.tags) & LIP_SYNC_TAGS)

    def bad(s: Shot) -> bool:
        return _dark(s)

    def prev_color() -> tuple | None:
        if not picks:
            return None
        last = picks[-1]
        return _color_at(colors, last.shot.footage, last.start + last.length_used)

    def theme(s: Shot) -> str | None:
        tags = set(s.tags)
        return next((name for name, ts in THEMES if tags & ts), None)

    def run_len() -> int:
        n, th = 0, theme(picks[-1].shot)
        for pk in reversed(picks):
            if theme(pk.shot) != th:
                break
            n += 1
        return n

    def value(s: Shot, a: float) -> float:
        if not picks:  # the opener: one of the best shots (whatever is in it), chosen by the clip's seed
            return (1.0 if s.id == opener else 0.0) + s.score
        share = file_uses.get(s.footage, 0) / len(picks)
        novel = len(set(s.tags) - shown_tags - BAD_TAGS)
        th, last_th = theme(s), theme(picks[-1].shot)
        run = 0.0
        if th is not None and th == last_th:
            n = run_len()
            run = THEME_BONUS if n < 2 else (THEME_BONUS * 0.25 if n < THEME_RUN else -THEME_BONUS * 2)
        return (-_color_dist(prev_color(), _color_at(colors, s.footage, a)) + NOVEL_TAG_BONUS * novel
                + QUALITY_WEIGHT * (s.score - FILE_SHARE_PENALTY * share) + bias[s.footage] + run)

    def take(s: Shot, ref: str, a: float, slot: float, speed: float) -> None:
        nonlocal repeat_s
        speed = _clamp(speed, 0.5, 1.0)
        pool.use(s.footage, a, a + slot * speed)
        if file_uses.get(s.footage):
            repeat_s += slot
        used_refs.add(ref)
        file_uses[s.footage] = file_uses.get(s.footage, 0) + 1
        shown_tags.update(s.tags)
        pk = _Pick(ref=ref, shot=s, start=a, speed=speed)
        pk.length_used = slot * speed
        picks.append(pk)

    def free_len(s: Shot) -> tuple[float, float, float]:
        a, b = pool.free(s.footage, s.start, s.end)
        return a, b, b - a

    def spread_start(s: Shot, need: float) -> float | None:
        """Start of a free piece of `s` as far as possible from the file's used pieces (a time skip).
        Short footage (it must be slowed to fill the clip): no spread, it would leave gaps too small to use."""
        if factor < 1.0:
            a, _, n = free_len(s)
            return a if n >= need - EPS else None
        used = pool.used.get(s.footage, [])
        end = min(s.end, durations.get(s.footage, s.end))
        best, best_d = None, -1.0
        n = int((end - need - s.start) / 0.25 + EPS)
        for k in range(n + 1):
            a = s.start + k * 0.25
            b = a + need
            if any(a < ub - EPS and b > ua + EPS for ua, ub in used):
                continue
            d = min((min(abs(a - ub), abs(ua - b)) for ua, ub in used), default=0.0)
            if d > best_d:
                best, best_d = a, d
        return best

    def new_file_cands(allow_bad: bool) -> list[tuple[float, Shot, float, float]]:
        out = []
        for s in shots:
            if s.id in used_refs or file_uses.get(s.footage) or (bad(s) and not allow_bad):
                continue
            speed = factor if can_slow(s) else 1.0
            a, _, n = free_len(s)
            if n >= slot * speed - EPS:
                out.append((value(s, a), s, a, speed))
        return out

    def repeat_cands(allow_bad: bool) -> list[tuple[float, Shot, float, float]]:
        prev = picks[-1].shot.footage if picks else None
        out = []
        for f, fshots in by_file.items():
            if not file_uses.get(f) or (f == prev and len(file_uses) > 1):
                continue
            for s in fshots:
                if bad(s) and not allow_bad:
                    continue
                speed = factor if can_slow(s) else 1.0
                a = spread_start(s, slot * speed)
                if a is not None:
                    out.append((value(s, a), s, a, speed))
        return out

    def take_repeat(c: tuple[float, Shot, float, float]) -> None:
        _, s, a, speed = c
        remainder_n[s.id] = remainder_n.get(s.id, 0) + 1
        take(s, f"{s.id}~{remainder_n[s.id]}", a, slot, speed)

    for slot in slots:
        # a) a clean shot from a file not used yet
        cands = new_file_cands(allow_bad=False)
        if cands:
            _, s, a, speed = max(cands, key=lambda c: c[0])
            take(s, s.id, a, slot, speed)
            continue
        # b) a repeat inside the reel's repeat budget, far from the file's used pieces
        if repeat_s + slot <= REPEAT_MAX_S + EPS:
            cands = repeat_cands(allow_bad=False)
            if cands:
                take_repeat(max(cands, key=lambda c: c[0]))
                continue
        # c) a dark/blurry shot from an unused file, then any repeat (footage too short for the rules)
        cands = new_file_cands(allow_bad=True)
        if cands:
            _, s, a, speed = max(cands, key=lambda c: c[0])
            take(s, s.id, a, slot, speed)
            continue
        cands = repeat_cands(allow_bad=False) or repeat_cands(allow_bad=True)
        if cands:
            take_repeat(max(cands, key=lambda c: c[0]))
            continue
        # d) the longest unused shot, slowed down (never a lip-sync shot)
        cands = [(free_len(s), s) for s in shots if s.id not in used_refs and can_slow(s)]
        cands = [(f, s) for f, s in cands if f[2] >= slot * 0.5 - EPS]
        if cands:
            prev = picks[-1].shot.footage if picks else None
            (a, _, n), s = max(cands, key=lambda c: (c[1].footage != prev, c[0][2]))
            take(s, s.id, a, slot, n / slot)
            continue
        # e) the unused remainder of a shot already used (a different footage moment)
        cands = [(free_len(s), s) for s in shots]
        cands = [(f, s) for f, s in cands if f[2] >= slot - EPS or (can_slow(s) and f[2] >= slot * 0.5 - EPS)]
        if cands:
            prev = picks[-1].shot.footage if picks else None
            (a, _, n), s = max(cands, key=lambda c: (c[1].footage != prev, c[0][2], c[1].score))
            remainder_n[s.id] = remainder_n.get(s.id, 0) + 1
            speed = (factor if n >= slot * factor - EPS else n / slot) if can_slow(s) else 1.0
            take(s, f"{s.id}~{remainder_n[s.id]}", a, slot, speed)
            continue
        # f) last resort: any free footage in any file, else the best shot again (never crash)
        best = None
        for file, dur in durations.items():
            a, b = pool.free(file, 0.0, dur)
            if best is None or b - a > best[2] - best[1]:
                best = (file, a, b)
        if best and best[2] - best[1] >= slot * 0.5 - EPS:
            file, a, b = best
            s = Shot(id=f"{file}@{a:.2f}", footage=file, start=a, end=b, score=0.0)
            take(s, s.id, a, slot, (b - a) / slot)
        else:
            # footage truly exhausted: repeat, but spread the starts over the file instead of one moment
            s = max(shots, key=lambda x: x.score)
            dur = durations.get(s.footage, s.end)
            span = slot * 0.5
            room = max(0.0, dur - span)
            a = (len(picks) * 0.618034 * dur) % room if room > EPS else 0.0
            take(s, f"{s.id}~r{len(picks)}", a, slot, 0.5)
    return picks


# ---------- effects ----------

def _effects(pack_id: PackId, length: float, shake_at: list[float], transition_at: list[float],
             markers: Markers, chorus_starts: list[float]) -> list[Effect]:
    pack = PACKS[pack_id]
    out: list[tuple[float, EffectType, float, float]] = []
    for t in shake_at:  # the beat-3 cut of each double-cut bar
        if t + SHAKE_DURATION <= length + EPS:
            out.append((t, "shake", SHAKE_DURATION, SHAKE_INTENSITY))
    hits: list[float] = [0.0] + transition_at + [x[0] for x in out]  # one hit per beat

    # One hit per beat: two hits (cut, beat effect, shake) are at least one beat apart.
    gaps = [b - a for a, b in zip(markers.beats, markers.beats[1:])]
    min_gap = sorted(gaps)[len(gaps) // 2] - 0.02 if gaps else ONE_HIT_GAP

    def free_beat(t: float) -> bool:
        return all(abs(t - h) >= min_gap for h in hits)

    chorus = [s for s in markers.sections if s.label == "chorus"]
    if pack.beat_effects:
        k = 0
        last_bar = -10 ** 9
        for t in markers.snares:
            bar = bisect.bisect_right(markers.downbeats, t + EPS) - 1
            if not _in_chorus(t, chorus) or not free_beat(t) or bar - last_bar < BEAT_FX_EVERY_BARS:
                continue
            kind = pack.beat_effects[k % len(pack.beat_effects)]
            dur, inten = _BEAT_FX[kind]
            if t + dur > length + EPS:
                continue
            out.append((t, kind, dur, inten))
            hits.append(t)
            last_bar = bar
            k += 1
    if pack.shake_on_vocal_peaks:
        for t in markers.vocal_peaks:
            if t + SHAKE_DURATION <= length + EPS and free_beat(t):
                out.append((t, "shake", SHAKE_DURATION, SHAKE_INTENSITY))
                hits.append(t)
    if pack.build_zoom:
        lo, hi = LIMITS["effect_duration"]["build_zoom"]
        for c in chorus_starts:
            if lo - EPS <= c <= length + EPS:
                dur = min(hi, c)
                out.append((c - dur, "build_zoom", dur, 1.0))
    out.sort(key=lambda e: e[0])
    return [Effect(id=f"e{i + 1}", t=t, type=kind, duration=d, intensity=x) for i, (t, kind, d, x) in enumerate(out)]


# ---------- footage colours (for colour matching), cached by file content ----------

def _colors_one(src: Path) -> list:
    from analysis.media import color_samples
    st = src.stat()
    key = hashlib.sha1(f"{COLORS_VERSION}|{src.name}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:16]
    cache = config.OUT / "cache" / "colors" / f"{key}.json"
    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))
    samples = [[t, list(c)] for t, c in color_samples(src)]
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(".tmp")
    tmp.write_text(json.dumps(samples), encoding="utf-8")
    tmp.replace(cache)
    return samples


def footage_colors(job_id: str, files: list[str]) -> Colors:
    """Mean colour samples per footage file of a job (from data/<job>/footage, else its proxy). Missing or
    unreadable files are left out: the clip is then built without colour matching for them."""
    def find(name: str) -> Path | None:
        for p in (config.DATA / job_id / "footage" / name, config.OUT / job_id / "proxies" / name):
            if p.is_file():
                return p
        return None

    paths = {f: find(f) for f in files}
    todo = [(f, p) for f, p in paths.items() if p is not None]
    if not todo:
        return {}

    def one(item: tuple[str, Path]) -> tuple[str, list]:
        try:
            return item[0], _colors_one(item[1])
        except Exception:  # noqa: BLE001 - colour matching is a nicety, never a failure
            return item[0], []

    with ThreadPoolExecutor(max_workers=8) as ex:
        return {f: c for f, c in ex.map(one, todo) if c}


def song_hats(job_id: str) -> list[tuple[float, float]]:
    """Hi-hat hits of a job's song (analysis.song.hat_onsets), cached by file content. [] if unavailable."""
    from analysis.song import hat_onsets
    for wav in (config.OUT / job_id / "song.wav", config.DATA / job_id / "song.wav"):
        if wav.is_file():
            break
    else:
        return []
    try:
        st = wav.stat()
        with wav.open("rb") as fh:
            head = fh.read(1 << 20)
        key = hashlib.sha1(f"hats1|{st.st_size}|".encode() + head).hexdigest()[:16]
        cache = config.OUT / "cache" / "hats" / f"{key}.json"
        if cache.is_file():
            return [tuple(x) for x in json.loads(cache.read_text(encoding="utf-8"))]
        hats = hat_onsets(wav)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(hats), encoding="utf-8")
        return hats
    except Exception:  # noqa: BLE001 - hats are a nicety; syllables and downbeats still drive the cuts
        return []


def _caption_look(chosen: CaptionStyle | None, pack: PackId) -> CaptionStyle:
    """The user's caption style if they picked one; else the draft's own look (one per pack)."""
    if chosen is not None and chosen != CaptionStyle():
        return chosen.model_copy()
    return CAPTION_LOOKS[pack].model_copy()


# ---------- build ----------

def _markers(song: SongAnalysis, s: float, e: float, vocal_peaks: list[float]) -> Markers:
    def win(ts: list[float]) -> list[float]:
        return [t - s for t in ts if s - EPS <= t <= e + EPS]

    kicks, snares = kicks_snares(song.beats, song.beat_positions)
    sections = [Section(start=max(x.start, s) - s, end=min(x.end, e) - s, label=x.label)
                for x in song.sections if x.end > s + EPS and x.start < e - EPS]
    return Markers(beats=win(song.beats), downbeats=win(song.downbeats), kicks=win(kicks), snares=win(snares),
                   vocal_peaks=win(sorted(vocal_peaks)), sections=sections)


GENERATED_UNDER_S = 20.0  # less footage than this (or none): the 16:9 generated-image visualizer, clips unused
COLLAGE_UNDER_S = 40.0  # 20-40 s: a slow 9:16 collage; 40 s or more: the normal edit (both with the live lyrics)
COLLAGE_BARS = 2  # one clip per 2 bars: slow, no harsh random cuts
FADE_S = 0.6  # crossfade length; keep in step with packages/composition/src/timing.ts


def build_project(*, job_id: str, clip_id: str, plan: ClipPlan, song: SongAnalysis, words: list[WordTiming],
                  shots: list[Shot], footage_durations: dict[str, float], vocal_peaks: list[float],
                  caption_style: CaptionStyle | None, pack: PackId, look: LookId, seed: int,
                  ai_pick: bool, colors: Colors | None = None,
                  hats: list[tuple[float, float]] | None = None, visual_styles: list[str] | None = None,
                  symbol_placement: str | None = None) -> Project:
    s, e = fit_window(song, plan.start, plan.length)
    length = round(e - s, 6)
    usable = sum(footage_durations.get(f, 0.0) for f in {sh.footage for sh in shots})
    mode: str | None
    if not shots or usable < GENERATED_UNDER_S:  # no or too little footage: the generated 16:9 visualizer
        placements, shake_at, mode = [], [], "visualizer"
    elif usable < COLLAGE_UNDER_S:  # 20-40 s: a slow collage of every clip with the live lyrics on top
        placements, shake_at, mode = _collage(song, s, e, length, shots, footage_durations, seed), [], "collage"
    else:  # enough footage: the beat-cut edit with the visualizer's live lyrics as an overlay
        placements, shake_at = _beat_cut_edit(job_id, plan, song, s, e, length, words, shots, footage_durations,
                                              colors, hats, pack, seed)
        mode = "overlay"
    markers = _markers(song, s, e, vocal_peaks)
    chorus_starts = [x.start - s for x in song.sections if x.label == "chorus"]
    rng = random.Random(seed)
    audio = Audio(src="song.wav", fade_in=rng.choice([0.0, 0.4]), fade_out=rng.choice([0.0, 0.8]))
    effects = [] if mode in ("collage", "visualizer") else _effects(pack, length, shake_at,
                                                    [x.clip_t for x in placements if x.transition_in != "none"],
                                                    markers, chorus_starts)
    project = Project(
        job_id=job_id, clip_id=clip_id, song_start=s, length=length,
        part=plan.part, style=plan.style, pack=pack, look=look, seed=seed,
        caption_style=_caption_look(caption_style, pack), adjustment=LOOKS[look].model_copy(),
        shots=placements, effects=effects,
        captions=build_lines(words, s, e), audio=audio, markers=markers,
        meta=Meta(reason=plan.reason, tiktok_caption=plan.tiktok_caption, ai_pick=ai_pick, edited_by="ai"),
        visual=_visual(seed, visual_styles, symbol_placement, mode) if mode else None,
        **({"width": 1920, "height": 1080} if mode == "visualizer" else {}),
    )
    return validate_project(project, song)


def _beat_cut_edit(job_id: str, plan: ClipPlan, song: SongAnalysis, s: float, e: float, length: float,
                   words: list[WordTiming], shots: list[Shot], footage_durations: dict[str, float],
                   colors: Colors | None, hats: list[tuple[float, float]] | None, pack: PackId,
                   seed: int) -> tuple[list[ShotPlacement], list[float]]:
    """The normal edit: cuts on syllables/hats/downbeats, camera-roll shot choice, transitions and shakes."""
    if hats is None:
        hats = song_hats(job_id)
    plan_cuts = cut_plan(song, s, e, plan.style, song.sections, onsets=[w.start for w in words], hats=hats,
                         target_s=plan.trend.cut_every_s if plan.trend else None)
    cuts = [t for t, _ in plan_cuts]
    kinds = ["start"] + [k for _, k in plan_cuts]
    bounds = [0.0] + cuts + [length]
    slots = [b - a for a, b in zip(bounds, bounds[1:])]
    if colors is None:
        colors = footage_colors(job_id, sorted({sh.footage for sh in shots}))
    picks = _fill(slots, shots, footage_durations, colors, seed)
    p = PACKS[pack]
    placements = []
    down_n = 0
    shake_at: list[float] = []
    shake_bars: set[int] = set()
    clip_downs = [d - s for d in song.downbeats if s - EPS <= d <= e + EPS]
    for i, (pick, t, slot) in enumerate(zip(picks, bounds, slots)):
        # A transition on every other downbeat cut; a shake on a syllable cut, at most once per bar.
        transition = "none"
        if kinds[i].startswith("down"):
            if p.transitions and down_n % 2 == 0:
                transition = p.transitions[(down_n // 2) % len(p.transitions)]
            down_n += 1
        if "syll" in kinds[i] and transition == "none" and p.shake_on_double:
            bar_i = bisect.bisect_right(clip_downs, t + EPS) - 1
            if bar_i not in shake_bars:
                shake_bars.add(bar_i)
                shake_at.append(t)
        placements.append(ShotPlacement(
            id=f"s{i + 1}", shot_ref=pick.ref, clip_t=t, length=slot,
            footage=f"proxies/{pick.shot.footage}", footage_start=pick.start,
            footage_duration=footage_durations.get(pick.shot.footage, pick.shot.end),
            speed=pick.speed, frame_blend=pick.speed < 1.0,
            # one hit per cut: a transition replaces the punch-in, never both
            crop_x=_clamp(pick.shot.subject_x, 0.0, 1.0), crop_y=0.5, punch=p.punch if transition == "none" else 0.0,
            transition_in=transition,
        ))
    return placements, shake_at


def _collage(song: SongAnalysis, s: float, e: float, length: float, shots: list[Shot],
             durations: dict[str, float], seed: int = 0) -> list[ShotPlacement]:
    """Slow collage (tasks/visualizer.md): one clip every COLLAGE_BARS bars on downbeats; every clip used, in
    turn, as evenly as possible; one shared slow-down (never under 0.5x) so the footage covers the clip; a clip's
    pieces spread over the file (a time skip, not the same moment); crossfades between clips."""
    downs = [d for d in song.downbeats if s + EPS < d < e - LIMITS["min_cut"]]
    cuts = [round(d - s, 6) for i, d in enumerate(downs) if (i + 1) % COLLAGE_BARS == 0] if downs else []
    bounds = [0.0] + cuts + [length]
    slots = [b - a for a, b in zip(bounds, bounds[1:])]
    best: dict[str, Shot] = {}
    for sh in shots:
        if sh.footage not in best or sh.score > best[sh.footage].score:
            best[sh.footage] = sh
    files = sorted(best, key=lambda f: (-best[f].score, f))
    n, k = len(slots), len(files)
    need = sum(slots) + FADE_S * (n - 1)  # every clip but the last also plays under the next one's fade
    total = sum(durations.get(f, best[f].end) for f in files)
    speed = _clamp(total / need, 0.5, 1.0) if need > 0 else 1.0
    # every clip once per pass; each pass in a new (seeded) order so the sequence never repeats, and never the
    # same clip twice in a row across a pass boundary (judge: "the same sequence in the second half")
    rng = random.Random(seed * 7919 + 3)
    order: list[str] = []
    while len(order) < n:
        p = list(files)
        if order:
            for _ in range(8):
                rng.shuffle(p)
                if k < 2 or (p[0] != order[-1] and p != order[-k:]):
                    break
        order += p
    order = order[:n]
    uses_of = {f: order.count(f) for f in files}
    seen: dict[str, int] = {}
    out = []
    for i, (t, slot) in enumerate(zip(bounds, slots)):
        f = order[i]
        j = seen.get(f, 0)
        seen[f] = j + 1
        dur = durations.get(f, best[f].end)
        tail = FADE_S if i < n - 1 else 0.0
        sp = speed
        if (slot + tail) * sp > dur:  # a very short clip: slow it further, never under 0.5x
            sp = max(0.5, dur / (slot + tail))
        span = (slot + tail) * sp
        room = max(0.0, dur - span)
        m = uses_of[f]
        start = room * (j / (m - 1)) if m > 1 else room / 2
        out.append(ShotPlacement(
            id=f"s{i + 1}", shot_ref=f"{best[f].id}~c{j}", clip_t=t, length=slot,
            footage=f"proxies/{f}", footage_start=round(start, 3), footage_duration=dur,
            speed=round(sp, 4), frame_blend=sp < 1.0, crop_x=_clamp(best[f].subject_x, 0.0, 1.0), crop_y=0.5,
            punch=0.0, transition_in="none" if i == 0 else "fade",
        ))
    return out


# The generated visualizer's tree (13 Dec): object × accent × weather (rain = the refraction lens of
# tasks/rain-refraction.md; dry = texture only). The first four are the 4 drafts, spread so they differ as much as
# possible (all three objects, half neon, half rain); later drafts (variants) continue through the rest.
# The first 4 are the drafts. Black & white + off-white + dry is the flattest branch (job 1c8544a3 scored it 6.3), so
# it only comes after the first 4 (tasks/visual-remediation-2.md).
VARIANTS: list[tuple[str, str, str]] = [
    ("colour", "neon", "rain"), ("mono", "plain", "rain"), ("cd", "neon", "dry"), ("colour", "plain", "dry"),
    ("mono", "neon", "rain"), ("cd", "plain", "rain"), ("colour", "neon", "dry"), ("mono", "plain", "dry"),
    ("cd", "neon", "rain"), ("colour", "plain", "rain"), ("mono", "neon", "dry"), ("cd", "plain", "dry"),
]
NEONS = ["#38B6FF", "#FF2D95", "#B26BFF", "#9BFF3A"]  # electric cyan, hot pink, violet, lime
CRIMSON = [False, False, True, False]  # the optional crimson opening


def _variant(seed: int, placement: str | None) -> Visual:
    i = (seed - 1) % len(VARIANTS)
    obj, accent, weather = VARIANTS[i]
    neon = NEONS[(seed - 1) // 2 % len(NEONS)] if accent == "neon" else None
    return Visual(style="A", mode="visualizer", rain=0.0, placement=placement, typography="serif", object=obj,
                  weather=weather, crimson=CRIMSON[(seed - 1) % len(CRIMSON)], grain=False, accent_style=accent,
                  neon=neon)


def _visual(seed: int, picked: list[str] | None = None, placement: str | None = None,
            mode: str = "visualizer") -> Visual:
    """A visualizer reel. The generated 16:9 visualizer is a point in the tree of choices (_variant); the 9:16
    footage modes take turns through the picked styles, or every ready style."""
    if mode == "visualizer":
        return _variant(seed, placement)
    styles = [x for x in (picked or []) if x in VISUAL_RAIN] or list(VISUAL_RAIN)
    style = styles[(seed - 1) % len(styles)]
    return Visual(style=style, mode=mode, rain=VISUAL_RAIN[style] if mode == "visualizer" else 0.0,
                  placement=placement)


# ---------- validate ----------

def validate_project(p: Project, song: SongAnalysis | None = None) -> Project:
    """Clamp every value to LIMITS and make the shot track consistent. Idempotent."""
    q = p.model_copy(deep=True)
    length = q.length
    min_cut = LIMITS["min_cut"]
    shots = sorted(q.shots, key=lambda s: s.clip_t)
    if song is not None and song.beats:
        grid = [b - q.song_start for b in eighth_grid(song.beats)]
        for s in shots[1:]:
            s.clip_t = snap(s.clip_t, grid)
    kept = []
    for s in shots:
        if not kept:
            s.clip_t = 0.0
            kept.append(s)
        elif s.clip_t - kept[-1].clip_t >= min_cut - EPS and length - s.clip_t >= min_cut - EPS:
            kept.append(s)
    for i, s in enumerate(kept):
        s.length = (kept[i + 1].clip_t if i + 1 < len(kept) else length) - s.clip_t
        s.speed = _clamp(s.speed, *LIMITS["speed"])
        s.punch = _clamp(s.punch, *LIMITS["punch"])
        s.crop_x, s.crop_y = _clamp(s.crop_x, 0.0, 1.0), _clamp(s.crop_y, 0.0, 1.0)
        if s.length * s.speed > s.footage_duration + EPS:
            s.speed = max(LIMITS["speed"][0], s.footage_duration / s.length)
        span = s.length * s.speed
        if s.footage_start + span > s.footage_duration + EPS:
            s.footage_start = max(0.0, s.footage_duration - span)
        s.footage_start = max(0.0, s.footage_start)
    q.shots = kept

    effects = []
    for ef in sorted(q.effects, key=lambda x: x.t):
        if ef.t < -EPS or ef.t >= length:
            continue
        lo, hi = LIMITS["effect_duration"][ef.type]
        ef.duration = _clamp(ef.duration, lo, hi)
        ef.intensity = _clamp(ef.intensity, *LIMITS["intensity"])
        if ef.t + ef.duration > length + EPS:
            continue
        effects.append(ef)
    q.effects = effects

    for k, (lo, hi) in LIMITS["adjustment"].items():
        setattr(q.adjustment, k, _clamp(getattr(q.adjustment, k), lo, hi))
    q.audio.fade_in = _clamp(q.audio.fade_in, *LIMITS["fade_in"])
    q.audio.fade_out = _clamp(q.audio.fade_out, *LIMITS["fade_out"])
    for line in q.captions:
        line.words = [w for w in line.words if w.start < length]
    q.captions = [line for line in q.captions if line.words]
    return q
