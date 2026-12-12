import json
from pathlib import Path

import pytest

from analysis.markers import ensure_chorus, find_moments, kicks_snares, snap
from analysis.song import parse_allin1
from models import Section, WordTiming

FIXTURES = Path(__file__).parent / "fixtures"

LINES = ["Verse one line", "Second verse line", "Ține-mă aproape", "Tonight we dance",
         "Verse two here", "Another verse line", "Ține-mă aproape", "Tonight we dance"]
# line index → start time of its first word (chorus lines at 48.6 and 96.6)
LINE_T = [17.0, 20.0, 48.6, 52.0, 65.0, 68.0, 96.6, 100.0]


def _words() -> list[WordTiming]:
    out = []
    for i, (line, t) in enumerate(zip(LINES, LINE_T)):
        for j, w in enumerate(line.split()):
            out.append(WordTiming(w=w, start=t + j * 0.5, end=t + j * 0.5 + 0.4, line=i))
    return out


@pytest.fixture
def song():
    return parse_allin1(json.loads((FIXTURES / "allin1.json").read_text(encoding="utf-8")), duration=180.0)


def test_snap_picks_nearest():
    assert snap(1.26, [0.0, 0.5, 1.0, 1.5]) == 1.5 and snap(1.24, [0.0, 0.5, 1.0, 1.5]) == 1.0
    assert snap(3.0, []) == 3.0


def test_kicks_are_positions_1_and_3():
    kicks, snares = kicks_snares([0.0, 0.5, 1.0, 1.5, 2.0], [1, 2, 3, 4, 1])
    assert kicks == [0.0, 1.0, 2.0] and snares == [0.5, 1.5]


def test_moments_start_on_downbeats(song):
    moments = find_moments(song, _words(), [0.5] * 180)
    assert moments and all(min(abs(m.start - d) for d in song.downbeats) < 1e-6 for m in moments)
    assert {"chorus", "verse", "bridge", "prechorus_chorus"} <= {m.part for m in moments}
    assert all(0 <= m.energy <= 1 for m in moments)


def test_chorus_moment_has_lyric_and_energy(song):
    energy = [0.2] * 48 + [0.9] * 16 + [0.2] * 116
    m = next(m for m in find_moments(song, _words(), energy) if m.part == "chorus")
    assert m.start == 48.32 and m.lyric == "Ține-mă aproape" and m.energy > 0.8


def test_prechorus_chorus_moment_starts_at_prechorus(song):
    pre = [m for m in find_moments(song, _words(), [0.5] * 180) if m.part == "prechorus_chorus"]
    # no pre-chorus label in allin1 → 2 bars (4 s at 120 BPM) before each chorus
    assert [m.start for m in pre] == [44.32, 92.32, 124.32]


def test_prechorus_label_is_used_when_present(song):
    song.sections.insert(2, Section(start=40.32, end=48.32, label="prechorus"))
    song.sections[1] = Section(start=16.32, end=40.32, label="verse")
    pre = [m for m in find_moments(song, _words(), [0.5] * 180) if m.part == "prechorus_chorus"]
    assert pre[0].start == 40.32


def test_hook_moment_on_late_chorus_entry(song):
    # singer enters 2.5 bars into the first chorus
    words = [w.model_copy(update={"start": w.start + 5.0, "end": w.end + 5.0}) if w.line in (2, 3) else w for w in _words()]
    hooks = [m for m in find_moments(song, words, [0.5] * 180) if m.part == "hook"]
    assert hooks and hooks[0].start == 52.32 and hooks[0].lyric == "Ține-mă aproape"


def test_no_chorus_uses_repeated_lyrics(song):
    song.sections = [s.model_copy(update={"label": "verse"}) if s.label == "chorus" else s for s in song.sections]
    fixed = ensure_chorus(song, _words(), LINES)
    choruses = [s for s in fixed.sections if s.label == "chorus"]
    assert [c.start for c in choruses] == [48.32, 96.32]
    assert any(m.part == "chorus" and m.start == 48.32 for m in find_moments(fixed, _words(), [0.5] * 180))


def test_ensure_chorus_keeps_existing_chorus(song):
    assert ensure_chorus(song, _words(), LINES) == song


def _bare_song(song):
    """What the librosa fallback gives: beats and downbeats, no sections."""
    return song.model_copy(update={"sections": []})


def _energy(duration: float, loud: list[tuple[float, float]]) -> list[float]:
    return [0.9 if any(a <= t < b for a, b in loud) else 0.3 for t in range(int(duration))]


def test_no_sections_and_no_words_still_gives_moments(song):
    bare = _bare_song(song)
    ms = find_moments(bare, [], _energy(bare.duration, [(96.0, 112.0)]))
    assert len(ms) >= 4
    assert all(m.start in bare.downbeats for m in ms)
    assert all(m.start + 20 <= bare.duration for m in ms)  # room for a 20 s clip
    loudest = max(ms, key=lambda m: m.energy)
    assert loudest.part == "chorus" and 94.0 <= loudest.start <= 100.0
    starts = sorted(m.start for m in ms)
    assert min(b - a for a, b in zip(starts, starts[1:])) >= 8.0  # spread out, not 4 starts in one bar
    assert {m.part for m in ms} <= {"chorus", "verse"}


def test_sections_without_chorus_or_verse_labels_still_give_moments(song):
    odd = song.model_copy(update={"sections": [Section(start=0.0, end=song.duration, label="inst")]})
    assert find_moments(odd, [], _energy(odd.duration, [(40.0, 60.0)]))


def test_no_downbeats_at_all_still_gives_moments(song):
    flat = song.model_copy(update={"sections": [], "downbeats": [], "beats": []})
    ms = find_moments(flat, [], [0.5] * int(flat.duration))
    assert ms and all(0 <= m.start <= flat.duration - 20 for m in ms)
