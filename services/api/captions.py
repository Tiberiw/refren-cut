"""Word timings → karaoke caption lines (2–4 words each, in clip time)."""

import math

from config import LIMITS
from models import CaptionLine, Word, WordTiming

MAX_GAP = 0.6


def _chunks(run: list[WordTiming], hi: int) -> list[list[WordTiming]]:
    """Split one run into the fewest lines of at most `hi` words, as even as possible (5 → 3 + 2)."""
    k = math.ceil(len(run) / hi)
    base, extra = divmod(len(run), k)
    out, i = [], 0
    for n in range(k):
        size = base + (1 if n < extra else 0)
        out.append(run[i:i + size])
        i += size
    return out


def build_lines(words: list[WordTiming], start: float, end: float) -> list[CaptionLine]:
    """Words fully inside [start, end] (song time), grouped into lines in clip time.

    A new line starts when the lyric line changes or the singer pauses more than 0.6 s.
    Lyric lines shorter than 2 words stay as they are.
    """
    hi = LIMITS["caption_words_per_line"][1]
    inside = sorted((w for w in words if w.start >= start and w.end <= end), key=lambda w: w.start)
    runs: list[list[WordTiming]] = []
    for w in inside:
        if runs and runs[-1][-1].line == w.line and w.start - runs[-1][-1].end <= MAX_GAP:
            runs[-1].append(w)
        else:
            runs.append([w])
    lines = []
    for run in runs:
        for chunk in _chunks(run, hi):
            lines.append(CaptionLine(
                id=f"l{len(lines) + 1}",
                words=[Word(w=w.w, start=round(w.start - start, 3), end=round(w.end - start, 3)) for w in chunk],
                y=LIMITS["caption_y"],
            ))
    return lines
