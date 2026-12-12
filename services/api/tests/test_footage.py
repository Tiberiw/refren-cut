import json
import sys
import types

import pytest

from fakes import FakeLlm
from models import Shot


@pytest.fixture
def fake_media(monkeypatch):
    """Stands in for analysis/media.py (lane B) with the planned function names."""
    m = types.ModuleType("analysis.media")
    m.durations = {"a.mp4": 60.0, "b.mp4": 6.0}
    m.probe_duration = lambda p: m.durations[p.name]
    # energy per second: calm 3 s, then busy 3 s
    m.motion_scan = lambda p: [0.1, 0.1, 0.1, 0.8, 0.9, 0.8]
    monkeypatch.setitem(sys.modules, "analysis.media", m)
    import analysis
    monkeypatch.setattr(analysis, "media", m, raising=False)
    return m


@pytest.fixture
def footage(tmp_path):
    for name in ("a.mp4", "b.mp4"):
        (tmp_path / name).write_bytes(b"\x00")
    return [tmp_path / "a.mp4", tmp_path / "b.mp4"]


def gemini(*shots) -> str:
    return json.dumps({"shots": [dict(start=s, end=e, score=sc, subject_x=0.4, tags=t) for s, e, sc, t in shots]})


def test_split_long_makes_chunks_at_most_4s():
    from analysis.footage import split_long
    out = split_long([Shot(id="x", footage="a.mp4", start=0, end=10, score=0.7, tags=["crowd"])])
    assert len(out) == 3
    assert all(s.end - s.start <= 4.0 + 1e-9 for s in out)
    assert [s.start for s in out] == [0, out[0].end, out[1].end] and out[-1].end == 10
    assert len({s.id for s in out}) == 3
    assert all(s.tags == ["crowd"] and s.score == 0.7 for s in out)


def test_gemini_shots_used(fake_media, footage, tmp_path):
    from analysis.footage import analyse_footage
    llm = FakeLlm([gemini((0, 3, 0.9, ["artist_face"])), gemini((0, 6, 0.5, ["crowd"]))])
    shots = analyse_footage(llm, footage, tmp_path)
    a = [s for s in shots if s.footage == "a.mp4"]
    assert a[0].tags == ["artist_face"] and a[0].subject_x == 0.4
    assert {s.footage for s in shots} == {"a.mp4", "b.mp4"}


def test_gemini_failure_falls_back_to_motion(fake_media, footage, tmp_path):
    from analysis.footage import analyse_footage
    llm = FakeLlm(["nope", "nope", "nope", "nope"])
    shots = analyse_footage(llm, footage, tmp_path)
    assert shots and all(s.tags == [] for s in shots)
    busy = max(shots, key=lambda s: s.score)
    assert busy.start >= 3


def test_shots_clamped_to_file_duration(fake_media, footage, tmp_path):
    from analysis.footage import analyse_footage
    llm = FakeLlm([gemini((50, 99, 0.8, ["stage"])), gemini((0, 6, 0.5, []))])
    shots = [s for s in analyse_footage(llm, footage, tmp_path) if s.footage == "a.mp4"]
    assert max(s.end for s in shots) == 60.0


def test_tiny_and_inverted_shots_dropped(fake_media, footage, tmp_path):
    from analysis.footage import analyse_footage
    llm = FakeLlm([gemini((0, 0.2, 0.9, []), (5, 4, 0.9, []), (10, 13, 0.6, [])), gemini((0, 6, 0.5, []))])
    shots = [s for s in analyse_footage(llm, footage, tmp_path) if s.footage == "a.mp4"]
    assert [(s.start, s.end) for s in shots] == [(10, 13)]


def test_dark_shots_downscored(fake_media, footage, tmp_path):
    from analysis.footage import analyse_footage
    llm = FakeLlm([gemini((0, 3, 0.9, ["dark"]), (3, 6, 0.9, ["closeup"])), gemini((0, 6, 0.5, []))])
    a = {s.start: s for s in analyse_footage(llm, footage, tmp_path) if s.footage == "a.mp4"}
    assert a[0].score == pytest.approx(0.27)
    assert a[3].score == pytest.approx(0.9)


def test_ids_unique_across_files(fake_media, footage, tmp_path):
    from analysis.footage import analyse_footage
    llm = FakeLlm([gemini((0, 10, 0.9, [])), gemini((0, 6, 0.5, []))])
    shots = analyse_footage(llm, footage, tmp_path)
    assert len({s.id for s in shots}) == len(shots)
    assert all(s.id.startswith(("a-", "b-")) for s in shots)


def test_analyse_file_uploads_the_small_copy_but_names_and_times_follow_the_proxy(fake_media, footage, tmp_path):
    from analysis.footage import analyse_file
    small = tmp_path / "small-a.mp4"
    small.write_bytes(b"\x00")
    llm = FakeLlm([gemini((0, 3, 0.9, ["artist_face"]))])
    shots, source = analyse_file(llm, footage[0], tmp_path, upload=small)
    assert llm.files == [[small]]
    assert source == "gemini" and shots[0].footage == "a.mp4"
    assert "a.mp4" in llm.prompts[0] and "60.0" in llm.prompts[0]


def batch_answer(*files) -> str:
    """files: (index, name, [(start, end, score, tags)])"""
    return json.dumps({"files": [{"index": i, "file": n, "shots": [dict(start=s, end=e, score=sc, subject_x=0.3, tags=t)
                                                                   for s, e, sc, t in shots]}
                                 for i, n, shots in files]})


def test_one_request_watches_several_files_and_answers_map_back(fake_media, footage, tmp_path):
    from analysis.footage import analyse_batch
    small = [tmp_path / "small-a.mp4", tmp_path / "small-b.mp4"]
    for p in small:
        p.write_bytes(b"\x00")
    llm = FakeLlm([batch_answer((1, "a.mp4", [(0, 3, 0.9, ["artist_face"])]), (2, "b.mp4", [(1, 5, 0.6, ["crowd"])]))])
    out = analyse_batch(llm, list(zip(footage, small)), tmp_path)
    assert len(llm.prompts) == 1 and llm.files == [small]
    assert "1. a.mp4 (60.0 s)" in llm.prompts[0] and "2. b.mp4 (6.0 s)" in llm.prompts[0]
    (a, sa), (b, sb) = out
    assert sa == sb == "gemini"
    assert a[0].footage == "a.mp4" and a[0].tags == ["artist_face"]
    assert b[0].footage == "b.mp4" and b[0].start == 1 and b[0].end == 5


def test_a_file_missing_from_the_answer_falls_back_alone(fake_media, footage, tmp_path):
    from analysis.footage import analyse_batch
    llm = FakeLlm([batch_answer((1, "a.mp4", [(0, 3, 0.9, ["crowd"])]))])
    (a, sa), (b, sb) = analyse_batch(llm, [(f, None) for f in footage], tmp_path)
    assert sa == "gemini" and sb == "motion" and b  # b.mp4 gets motion-scan shots


def test_batch_failure_falls_back_to_motion_for_every_file(fake_media, footage, tmp_path):
    from analysis.footage import analyse_batch
    llm = FakeLlm(["not json", "still not json"])
    out = analyse_batch(llm, [(f, None) for f in footage], tmp_path)
    assert [src for _, src in out] == ["motion", "motion"] and all(shots for shots, _ in out)
