import subprocess

import pytest

import measure
from models import Measures


def test_on_beat_share_counts_cuts_within_a_tenth_of_a_second():
    beats = [0.5, 1.0, 1.5, 2.0]
    assert measure.on_beat_share([0.52, 1.3, 1.98, 2.5], beats) == 0.5
    assert measure.on_beat_share([], beats) is None
    assert measure.on_beat_share([1.0], []) is None


def test_hook_time_is_when_loudness_first_reaches_70_percent_of_its_peak():
    rms = [0.1, 0.2, 0.3, 0.75, 1.0, 0.9]
    assert measure.hook_time(rms, hop_s=0.5) == 1.5
    assert measure.hook_time([0, 0, 0], hop_s=0.5) is None


@pytest.fixture(scope="module")
def three_colours(tmp_path_factory):
    """3 s of red, blue, green (cuts at 1 s and 2 s) with a tone that gets loud at 2 s."""
    d = tmp_path_factory.mktemp("m")
    out = d / "cuts.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", "color=c=red:size=320x568:rate=30:duration=1",
        "-f", "lavfi", "-i", "color=c=blue:size=320x568:rate=30:duration=1",
        "-f", "lavfi", "-i", "color=c=green:size=320x568:rate=30:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
        "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];[3:a]volume='if(lt(t,2),0.05,1)':eval=frame[a]",
        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out),
    ], check=True)
    return out


def test_measure_finds_the_cuts_and_the_hook(three_colours):
    m = measure.measure(three_colours)
    assert isinstance(m, Measures)
    assert m.cuts == 2
    assert m.duration == pytest.approx(3.0, abs=0.1)
    assert m.cuts_per_s == pytest.approx(2 / 3, abs=0.05)
    assert m.hook_s == pytest.approx(2.0, abs=0.15)


@pytest.fixture(scope="module")
def dark_cuts(tmp_path_factory):
    """Two near-black shots (cut at 1 s): a fixed threshold misses this, the dark threshold doesn't."""
    out = tmp_path_factory.mktemp("d") / "dark.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", "color=c=0x101010:size=320x568:rate=30:duration=1",
        "-f", "lavfi", "-i", "color=c=0x2a1010:size=320x568:rate=30:duration=1",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", str(out),
    ], check=True)
    return out


def test_cuts_are_found_in_dark_footage(dark_cuts):
    assert measure.mean_luma(dark_cuts) < measure.DARK_LUMA
    assert measure.cut_times(dark_cuts) == [pytest.approx(1.0, abs=0.05)]


def test_measure_on_a_missing_file_returns_none(tmp_path):
    assert measure.measure(tmp_path / "nope.mp4") is None
