import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from analysis import song as song_mod
from analysis.song import analyse_song, analyse_song_fallback, parse_allin1, waveform_peaks

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def allin1_raw() -> dict:
    return json.loads((FIXTURES / "allin1.json").read_text(encoding="utf-8"))


@pytest.fixture
def click_wav(tmp_path) -> Path:
    """20 s, 120 BPM click track, accented on every 4th beat (bar starts at 0.5 s)."""
    sr = 22050
    y = np.zeros(sr * 20, dtype=np.float32)
    click = np.sin(2 * np.pi * 1000 * np.arange(int(0.03 * sr)) / sr).astype(np.float32)
    for i, t in enumerate(np.arange(0.5, 19.5, 0.5)):
        s = int(t * sr)
        y[s:s + len(click)] += click * (1.0 if i % 4 == 0 else 0.4)
    p = tmp_path / "click.wav"
    sf.write(p, np.stack([y, y], axis=1), sr)
    return p


def test_parse_allin1_maps_fields(allin1_raw):
    s = parse_allin1(allin1_raw, duration=180.0)
    assert s.bpm == 120 and s.duration == 180.0
    assert len(s.beats) == len(s.beat_positions) and s.downbeats[0] == 0.32
    labels = [x.label for x in s.sections]
    assert "start" not in labels and "end" not in labels and labels.count("chorus") == 3


def test_replicate_failure_raises_and_caches_nothing(monkeypatch, click_wav, tmp_path):
    # The pipeline falls back to librosa itself and says so in the job log; a fallback must never be
    # cached as if allin1 had answered.
    def boom(*a, **k):
        raise RuntimeError("replicate down")
    monkeypatch.setattr(song_mod.replicate, "run", boom)
    with pytest.raises(RuntimeError, match="replicate down"):
        analyse_song(click_wav, tmp_path / "debug")
    assert not (tmp_path / "analysis" / "song.json").exists()


def test_fallback_beats(click_wav):
    s = analyse_song_fallback(click_wav)
    assert len(s.beats) > 20 and s.sections == []
    assert s.downbeats == s.beats[s.beat_positions.index(1)::4]
    assert abs(s.bpm - 120) < 5


def test_fallback_downbeats_on_accented_beats(click_wav):
    s = analyse_song_fallback(click_wav)
    # accents are at 0.5, 2.5, 4.5, ... → every downbeat within 60 ms of one
    assert all(min(abs(d - a) for a in np.arange(0.5, 19.5, 2.0)) < 0.06 for d in s.downbeats)


def test_analyse_song_uses_replicate_output_and_caches(monkeypatch, click_wav, tmp_path, allin1_raw):
    calls = []

    class FakeFile:
        def __init__(self, name, data): self.url, self._data = name, data
        def read(self): return self._data

    def fake_run(model, input):
        calls.append(model)
        return [FakeFile("https://x/viz.pdf", b"%PDF"), FakeFile("https://x/song.json", json.dumps(allin1_raw).encode())]

    monkeypatch.setattr(song_mod.replicate, "run", fake_run)
    debug = tmp_path / "job" / "debug"
    s1 = analyse_song(click_wav, debug)
    s2 = analyse_song(click_wav, debug)
    assert len(calls) == 1 and s1 == s2 and s1.bpm == 120
    assert (tmp_path / "job" / "analysis" / "song.json").exists()
    assert (debug / "allin1_raw.json").exists()


def test_waveform_peaks(click_wav):
    p = waveform_peaks(click_wav, n=100)
    assert len(p) == 100 and max(p) == pytest.approx(1.0) and min(p) >= 0


def test_allin1_gets_an_mp3_not_the_wav(monkeypatch, click_wav, tmp_path, allin1_raw):
    sent = []

    class FakeFile:
        def __init__(self, name, data): self.url, self._data = name, data
        def read(self): return self._data

    def fake_run(model, input):
        sent.append(input["music_input"].name)
        return [FakeFile("https://x/song.json", json.dumps(allin1_raw).encode())]

    monkeypatch.setattr(song_mod.replicate, "run", fake_run)
    analyse_song(click_wav, tmp_path / "debug")
    assert sent and sent[0].endswith(".mp3")


def test_hat_onsets_find_high_frequency_hits(tmp_path):
    import numpy as np
    import soundfile as sf
    from analysis.song import hat_onsets
    sr = 22050
    t = np.arange(int(sr * 4.0)) / sr
    y = 0.3 * np.sin(2 * np.pi * 60 * t)  # bass hum: no hats in it
    rng = np.random.default_rng(1)
    hits = [0.5, 1.0, 1.25, 2.0, 2.75, 3.5]
    for h in hits:
        i = int(h * sr)
        burst = rng.standard_normal(int(0.03 * sr)) * np.exp(-np.linspace(0, 6, int(0.03 * sr)))
        hp = np.diff(burst, prepend=0)  # crude high-pass: hats are bright
        y[i:i + len(hp)] += 0.6 * hp
    wav = tmp_path / "hats.wav"
    sf.write(wav, y, sr)
    found = hat_onsets(wav)
    assert all(0.0 <= s <= 1.0 for _, s in found)
    times = [x for x, _ in found]
    for h in hits:
        assert min(abs(h - x) for x in times) < 0.04, (h, times)
    assert len(found) <= len(hits) + 2
