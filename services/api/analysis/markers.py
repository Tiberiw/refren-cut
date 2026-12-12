"""Beat markers and candidate moments (where a clip may start)."""

import bisect

from models import Moment, Part, Section, SongAnalysis, WordTiming

try:  # lane A (Task 8) owns lyrics.repeated_block; use it as soon as it exists
    from lyrics import repeated_block
except ImportError:  # pragma: no cover — temporary stand-in with the same contract
    def repeated_block(lines: list[str]) -> tuple[int, int] | None:
        """(start, end) line index of the most repeated block of ≥ 2 consecutive lines."""
        norm = [l.strip().lower() for l in lines]
        best: tuple[int, int, int] | None = None  # (count, length, -start)
        for length in range(2, len(norm) // 2 + 1):
            for i in range(len(norm) - length + 1):
                block, count, j = norm[i:i + length], 0, 0
                while j <= len(norm) - length:
                    if norm[j:j + length] == block:
                        count, j = count + 1, j + length
                    else:
                        j += 1
                if count >= 2 and (best is None or (count, length, -i) > best):
                    best = (count, length, -i)
        return None if best is None else (-best[2], -best[2] + best[1] - 1)

PRECHORUS_BARS = 2
ENERGY_WINDOW = 8.0
_PRECHORUS_LABELS = {"prechorus", "pre-chorus", "pre_chorus"}


def snap(t: float, grid: list[float]) -> float:
    """Nearest grid point (grid sorted). Empty grid → t."""
    if not grid:
        return t
    i = bisect.bisect_left(grid, t)
    near = [g for g in grid[max(0, i - 1):i + 1]]
    return min(near, key=lambda g: (abs(g - t), g))


def _at_or_before(t: float, grid: list[float]) -> float:
    i = bisect.bisect_right(grid, t + 1e-6)
    return grid[i - 1] if i else (grid[0] if grid else t)


def kicks_snares(beats: list[float], beat_positions: list[int]) -> tuple[list[float], list[float]]:
    """Kicks on beats 1 and 3 of the bar, snares on 2 and 4."""
    kicks = [b for b, p in zip(beats, beat_positions) if p in (1, 3)]
    snares = [b for b, p in zip(beats, beat_positions) if p in (2, 4)]
    return kicks, snares


def _block_spans(words: list[WordTiming], lines: list[str], block: tuple[int, int]) -> list[tuple[float, float]]:
    """Time span of every occurrence of the repeated block in the sung words."""
    a, b = block
    target = [l.strip().lower() for l in lines[a:b + 1]]
    n = len(target)
    norm = [l.strip().lower() for l in lines]
    spans = []
    i = 0
    while i <= len(norm) - n:
        if norm[i:i + n] == target:
            ws = [w for w in words if i <= w.line < i + n]
            if ws:
                spans.append((min(w.start for w in ws), max(w.end for w in ws)))
            i += n
        else:
            i += 1
    return spans


def ensure_chorus(song: SongAnalysis, words: list[WordTiming], lyrics_lines: list[str]) -> SongAnalysis:
    """No `chorus` section → the most repeated lyric block becomes the chorus, snapped to downbeats."""
    if any(s.label == "chorus" for s in song.sections):
        return song
    block = repeated_block(lyrics_lines)
    if block is None:
        return song
    choruses = []
    for start, end in _block_spans(words, lyrics_lines, block):
        s = _at_or_before(start, song.downbeats)
        e = snap(end, song.downbeats)
        if e <= s:
            e = end
        choruses.append(Section(start=s, end=e, label="chorus"))
    if not choruses:
        return song
    # cut the old sections around the new choruses
    rest: list[Section] = []
    for sec in song.sections:
        pieces = [(sec.start, sec.end)]
        for c in choruses:
            nxt = []
            for a, b in pieces:
                if b <= c.start or a >= c.end:
                    nxt.append((a, b))
                else:
                    if a < c.start:
                        nxt.append((a, c.start))
                    if b > c.end:
                        nxt.append((c.end, b))
            pieces = nxt
        rest += [Section(start=a, end=b, label=sec.label) for a, b in pieces if b - a >= 1.0]
    sections = sorted(rest + choruses, key=lambda s: s.start)
    return song.model_copy(update={"sections": sections})


def _energy_at(energy: list[float], duration: float, t: float) -> float:
    """Mean of the evenly spaced energy envelope over [t, t + 8 s]."""
    if not energy or duration <= 0:
        return 0.0
    per = duration / len(energy)
    a = max(0, int(t / per))
    b = max(a + 1, int((t + ENERGY_WINDOW) / per))
    window = energy[a:b]
    return float(min(1.0, max(0.0, sum(window) / len(window)))) if window else 0.0


def _first_line_after(words: list[WordTiming], t: float) -> tuple[str, float | None]:
    after = [w for w in words if w.start >= t - 0.05]
    if not after:
        return "", None
    first = min(after, key=lambda w: w.start)
    line = [w for w in words if w.line == first.line]
    return " ".join(w.w for w in sorted(line, key=lambda w: w.start)), first.start


def find_moments(song: SongAnalysis, words: list[WordTiming], energy: list[float]) -> list[Moment]:
    """Candidate clip starts, all on downbeats.

    `energy` is any evenly spaced loudness envelope over the whole song (0–1), e.g. waveform peaks
    or RMS per second.
    """
    db = song.downbeats
    secs = song.sections
    out: dict[tuple[str, float], Moment] = {}

    def add(t: float, part: Part) -> None:
        start = snap(t, db)
        if start < 0 or start >= song.duration:
            return
        lyric, _ = _first_line_after(words, start)
        out.setdefault((part, start), Moment(start=start, part=part, lyric=lyric,
                                             energy=_energy_at(energy, song.duration, start)))

    for i, sec in enumerate(secs):
        if sec.label == "chorus":
            add(sec.start, "chorus")
            prev = secs[i - 1] if i > 0 else None
            if prev is not None and prev.label in _PRECHORUS_LABELS:
                add(prev.start, "prechorus_chorus")
            else:
                j = bisect.bisect_left(db, sec.start - 1e-6)
                floor = prev.start if prev is not None else 0.0
                k = j - PRECHORUS_BARS
                if k >= 0 and db[k] >= floor:
                    add(db[k], "prechorus_chorus")
            # hook: the downbeat before the singer's first chorus word, when it is a beat or more later
            _, first_word = _first_line_after(words, sec.start)
            if first_word is not None and first_word < sec.end:
                hook = _at_or_before(first_word, db)
                beat = 60.0 / song.bpm if song.bpm else 0.5
                if hook - snap(sec.start, db) >= beat - 1e-6:
                    add(hook, "hook")
        elif sec.label == "verse":
            add(sec.start, "verse")
        elif sec.label == "bridge":
            add(sec.start, "bridge")

    if not out:
        return _energy_moments(song, words, energy)
    return sorted(out.values(), key=lambda m: (m.start, m.part))


FALLBACK_MOMENTS = 6
FALLBACK_GAP = 12.0       # seconds between two fallback starts
FALLBACK_CHORUSES = 2     # the loudest ones are labelled chorus, the rest verse
MIN_CLIP = 20.0


def _energy_moments(song: SongAnalysis, words: list[WordTiming], energy: list[float]) -> list[Moment]:
    """No usable sections (allin1 and lyric timing both failed, or odd labels): the loudest downbeats,
    spread out, so a job still gets clips."""
    grid = song.downbeats or song.beats[::4] or [float(t) for t in range(0, int(song.duration), 2)]
    room = [t for t in grid if 0 <= t and t + MIN_CLIP <= song.duration + 1e-6] or [0.0]
    scored = sorted(room, key=lambda t: (-_energy_at(energy, song.duration, t), t))
    picked: list[float] = []
    for t in scored:
        if all(abs(t - p) >= FALLBACK_GAP for p in picked):
            picked.append(t)
        if len(picked) == FALLBACK_MOMENTS:
            break
    out = []
    for rank, t in enumerate(picked):
        lyric, _ = _first_line_after(words, t)
        out.append(Moment(start=t, part="chorus" if rank < FALLBACK_CHORUSES else "verse", lyric=lyric,
                          energy=_energy_at(energy, song.duration, t)))
    return sorted(out, key=lambda m: m.start)
