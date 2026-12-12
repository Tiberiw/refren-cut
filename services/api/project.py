"""Build project.json from a plan, and validate any project (AI- or human-edited) against the limits.

All times inside a Project are clip time: clip_t = song_t - song_start.
"""

import bisect
import random
from dataclasses import dataclass

from analysis.markers import kicks_snares, snap
from captions import build_lines
from config import LIMITS
from models import (Audio, CaptionStyle, ClipPlan, Effect, EffectType, LookId, Markers, Meta, PackId, Project,
                    Section, Shot, ShotPlacement, SongAnalysis, Style, WordTiming)
from packs import LOOKS, PACKS

EPS = 1e-6
LIP_SYNC_TAGS = {"artist_face", "closeup"}

# beats per shot: (in chorus, elsewhere)
_RHYTHM: dict[Style, tuple[int, int]] = {"calm": (8, 8), "normal": (4, 8), "hype": (2, 4)}

_BEAT_FX: dict[EffectType, tuple[float, float]] = {  # (duration, intensity)
    "punch_in": (0.3, 0.6), "whip": (0.25, 0.6), "flash": (0.1, 0.5),
}
SHAKE_DURATION, SHAKE_INTENSITY = 0.2, 0.5
ONE_HIT_GAP = 0.12  # fallback when the clip has no beats: two hits closer than this count as the same beat
FILE_SHARE_PENALTY = 0.6  # score lost at 100% of the clip so far from one file, so one file can't take over
SAME_KIND_BONUS = 0.2  # concert vs other footage: a clip stays with its opening shot's kind when scores are close
BAD_TAGS = {"dark", "blurry"}
CONCERT_TAGS = {"stage", "crowd"}


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _in_chorus(t: float, sections: list[Section]) -> bool:
    return any(s.label == "chorus" and s.start - EPS <= t < s.end - EPS for s in sections)


# ---------- timing ----------

def cut_times(song: SongAnalysis, start: float, end: float, style: Style, sections: list[Section]) -> list[float]:
    """Interior cut points in clip time, all on beats.

    calm: 2 bars · normal: 1 bar in chorus, 2 bars elsewhere · hype: ½ bar in chorus, 1 bar elsewhere.
    Never shorter than min_cut.
    """
    beats = song.beats
    if not beats:
        return []
    min_cut = LIMITS["min_cut"]
    chorus_n, other_n = _RHYTHM[style]
    i = bisect.bisect_left(beats, start - EPS)
    if i >= len(beats):
        return []
    cuts: list[float] = []
    while True:
        n = chorus_n if _in_chorus(beats[i], sections) else other_n
        j = i + n
        while j < len(beats) and beats[j] - beats[i] < min_cut:
            j += 1
        if j >= len(beats) or beats[j] > end - min_cut + EPS:
            break
        cuts.append(beats[j] - start)
        i = j
    return cuts


def fit_window(song: SongAnalysis, start: float, length: float) -> tuple[float, float]:
    """Start and end on downbeats, inside the song. Too close to the end → start moves earlier by whole bars."""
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
    after = [d for d in inside if d > s + EPS]
    e = snap(s + length, after) if after else song.duration
    if e - s < lo - EPS:
        longer = [d for d in after if d - s >= lo - EPS]
        e = longer[0] if longer else min(song.duration, s + lo)
    return s, e


# ---------- shot filling ----------

@dataclass
class _Pick:
    ref: str
    shot: Shot
    start: float
    speed: float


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


def _fill(slots: list[float], shots: list[Shot], durations: dict[str, float], prefer: set[str]) -> list[_Pick]:
    pool = _Footage(durations)
    total = sum(max(0.0, min(s.end, durations.get(s.footage, s.end)) - s.start) for s in shots)
    need_total = sum(slots)
    # Short footage: slow every slowable shot by one factor, with 10% slack so leftover pieces too small
    # for a slot don't force a repeat at the end.
    factor = 1.0 if total >= need_total or not need_total else max(0.5, 0.9 * total / need_total)
    used_refs: set[str] = set()
    remainder_n: dict[str, int] = {}
    picks: list[_Pick] = []

    def can_slow(s: Shot) -> bool:
        return not (set(s.tags) & LIP_SYNC_TAGS)

    file_uses: dict[str, int] = {}

    def concert(s: Shot) -> bool:
        return bool(set(s.tags) & CONCERT_TAGS)

    def rank(s: Shot) -> tuple[bool, bool, bool, float]:
        # Never the previous shot's file when another fits (back-to-back pieces read as one long shot),
        # no dark/blurry shot when a clean one fits, then the plan's tags, then score: minus the file's share
        # of the clip so far, plus a bonus for the opening shot's kind (concert or not) so the clip stays
        # visually consistent.
        prev = picks[-1].shot.footage if picks else None
        share = file_uses.get(s.footage, 0) / len(picks) if picks else 0.0
        same_kind = bool(picks) and concert(s) == concert(picks[0].shot)
        return (s.footage != prev, not (set(s.tags) & BAD_TAGS), bool(set(s.tags) & prefer),
                s.score - FILE_SHARE_PENALTY * share + (SAME_KIND_BONUS if same_kind else 0.0))

    def take(s: Shot, ref: str, a: float, slot: float, speed: float) -> None:
        speed = _clamp(speed, 0.5, 1.0)
        pool.use(s.footage, a, a + slot * speed)
        used_refs.add(ref)
        file_uses[s.footage] = file_uses.get(s.footage, 0) + 1
        picks.append(_Pick(ref=ref, shot=s, start=a, speed=speed))

    def free_len(s: Shot) -> tuple[float, float, float]:
        a, b = pool.free(s.footage, s.start, s.end)
        return a, b, b - a

    for slot in slots:
        # a) an unused shot long enough (slowed by the global factor when footage is short)
        cands = []
        for s in shots:
            if s.id in used_refs:
                continue
            speed = factor if can_slow(s) else 1.0
            a, _, n = free_len(s)
            if n >= slot * speed - EPS:
                cands.append((rank(s), s, a, speed))
        if cands:
            _, s, a, speed = max(cands, key=lambda c: c[0])
            take(s, s.id, a, slot, speed)
            continue
        # b) the longest unused shot, slowed down (never a lip-sync shot)
        cands = [(free_len(s), s) for s in shots if s.id not in used_refs and can_slow(s)]
        cands = [(f, s) for f, s in cands if f[2] >= slot * 0.5 - EPS]
        if cands:
            prev = picks[-1].shot.footage if picks else None
            (a, _, n), s = max(cands, key=lambda c: (c[1].footage != prev, c[0][2]))
            take(s, s.id, a, slot, n / slot)
            continue
        # c) the unused remainder of a shot already used (a different footage moment)
        cands = [(free_len(s), s) for s in shots]
        cands = [(f, s) for f, s in cands if f[2] >= slot - EPS or (can_slow(s) and f[2] >= slot * 0.5 - EPS)]
        if cands:
            prev = picks[-1].shot.footage if picks else None
            (a, _, n), s = max(cands, key=lambda c: (c[1].footage != prev, c[0][2], c[1].score))
            remainder_n[s.id] = remainder_n.get(s.id, 0) + 1
            # same slow-down as everything else when footage is short, so it doesn't run out early
            speed = (factor if n >= slot * factor - EPS else n / slot) if can_slow(s) else 1.0
            take(s, f"{s.id}~{remainder_n[s.id]}", a, slot, speed)
            continue
        # d) last resort: any free footage in any file, else the best shot again (never crash)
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

def _effects(pack_id: PackId, length: float, cuts: list[float], markers: Markers,
             chorus_starts: list[float]) -> list[Effect]:
    pack = PACKS[pack_id]
    hits: list[float] = [0.0] + cuts  # every cut already carries a punch-in / transition
    out: list[tuple[float, EffectType, float, float]] = []

    # One hit per beat: two hits (cut, beat effect, shake) are at least one beat apart.
    gaps = [b - a for a, b in zip(markers.beats, markers.beats[1:])]
    min_gap = sorted(gaps)[len(gaps) // 2] - 0.02 if gaps else ONE_HIT_GAP

    def free_beat(t: float) -> bool:
        return all(abs(t - h) >= min_gap for h in hits)

    chorus = [s for s in markers.sections if s.label == "chorus"]
    if pack.beat_effects:
        k = 0
        bars_hit: set[int] = set()
        for t in markers.snares:
            bar = bisect.bisect_right(markers.downbeats, t + EPS) - 1
            if not _in_chorus(t, chorus) or not free_beat(t) or bar in bars_hit:
                continue
            kind = pack.beat_effects[k % len(pack.beat_effects)]
            dur, inten = _BEAT_FX[kind]
            if t + dur > length + EPS:
                continue
            out.append((t, kind, dur, inten))
            hits.append(t)
            bars_hit.add(bar)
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


# ---------- build ----------

def _markers(song: SongAnalysis, s: float, e: float, vocal_peaks: list[float]) -> Markers:
    def win(ts: list[float]) -> list[float]:
        return [t - s for t in ts if s - EPS <= t <= e + EPS]

    kicks, snares = kicks_snares(song.beats, song.beat_positions)
    sections = [Section(start=max(x.start, s) - s, end=min(x.end, e) - s, label=x.label)
                for x in song.sections if x.end > s + EPS and x.start < e - EPS]
    return Markers(beats=win(song.beats), downbeats=win(song.downbeats), kicks=win(kicks), snares=win(snares),
                   vocal_peaks=win(sorted(vocal_peaks)), sections=sections)


def build_project(*, job_id: str, clip_id: str, plan: ClipPlan, song: SongAnalysis, words: list[WordTiming],
                  shots: list[Shot], footage_durations: dict[str, float], vocal_peaks: list[float],
                  caption_style: CaptionStyle | None, pack: PackId, look: LookId, seed: int,
                  ai_pick: bool) -> Project:
    s, e = fit_window(song, plan.start, plan.length)
    length = round(e - s, 6)
    cuts = cut_times(song, s, e, plan.style, song.sections)
    bounds = [0.0] + cuts + [length]
    slots = [b - a for a, b in zip(bounds, bounds[1:])]
    picks = _fill(slots, shots, footage_durations, set(plan.prefer_tags)) if shots else []
    p = PACKS[pack]
    placements = []
    for i, (pick, t, slot) in enumerate(zip(picks, bounds, slots)):
        transition = "none" if i == 0 else p.transitions[(i - 1) % len(p.transitions)]
        placements.append(ShotPlacement(
            id=f"s{i + 1}", shot_ref=pick.ref, clip_t=t, length=slot,
            footage=f"proxies/{pick.shot.footage}", footage_start=pick.start,
            footage_duration=footage_durations.get(pick.shot.footage, pick.shot.end),
            speed=pick.speed, frame_blend=pick.speed < 1.0,
            # one hit per cut: a transition replaces the punch-in, never both
            crop_x=_clamp(pick.shot.subject_x, 0.0, 1.0), crop_y=0.5, punch=p.punch if transition == "none" else 0.0,
            transition_in=transition,
        ))
    markers = _markers(song, s, e, vocal_peaks)
    chorus_starts = [x.start - s for x in song.sections if x.label == "chorus"]
    rng = random.Random(seed)
    audio = Audio(src="song.wav", fade_in=rng.choice([0.0, 0.4]), fade_out=rng.choice([0.0, 0.8]))
    project = Project(
        job_id=job_id, clip_id=clip_id, song_start=s, length=length,
        part=plan.part, style=plan.style, pack=pack, look=look, seed=seed,
        caption_style=caption_style or CaptionStyle(), adjustment=LOOKS[look].model_copy(),
        shots=placements, effects=_effects(pack, length, cuts, markers, chorus_starts),
        captions=build_lines(words, s, e), audio=audio, markers=markers,
        meta=Meta(reason=plan.reason, tiktok_caption=plan.tiktok_caption, ai_pick=ai_pick, edited_by="ai"),
    )
    return validate_project(project, song)


# ---------- validate ----------

def validate_project(p: Project, song: SongAnalysis | None = None) -> Project:
    """Clamp every value to LIMITS and make the shot track consistent. Idempotent."""
    q = p.model_copy(deep=True)
    length = q.length
    min_cut = LIMITS["min_cut"]
    shots = sorted(q.shots, key=lambda s: s.clip_t)
    if song is not None and song.beats:
        grid = [b - q.song_start for b in song.beats]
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
