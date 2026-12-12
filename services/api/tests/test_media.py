import json
import subprocess
from pathlib import Path

import pytest

from analysis.media import (analysis_copy, compress_audio, judge_copy, extract_frames, make_proxy, motion_scan, prepare_song,
                            probe_duration, thumbnail)


@pytest.fixture(scope="module")
def video(tmp_path_factory) -> Path:
    """6 s, 1920x1080 test video with an audio track."""
    p = tmp_path_factory.mktemp("media") / "src.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=6",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
         "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(p)],
        check=True,
    )
    return p


def _streams(path: Path) -> list[dict]:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)["streams"]


def test_probe_duration_close(video):
    assert abs(probe_duration(video) - 6.0) < 0.1


def test_proxy_has_short_gop_and_no_audio(video, tmp_path):
    proxy = make_proxy(video, tmp_path / "proxy.mp4")
    streams = _streams(proxy)
    assert [s["codec_type"] for s in streams] == ["video"]
    v = streams[0]
    assert v["codec_name"] == "h264"
    # short side 1080 (not long side): a 9:16 crop of a landscape shot stays sharp
    assert (v["width"], v["height"]) == (1920, 1080)
    # keyframe at least every 0.5 s (15 frames at 30 fps)
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-skip_frame", "nokey",
         "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(proxy)],
        check=True, capture_output=True, text=True).stdout
    keys = [float(x.strip(",")) for x in out.split() if x.strip(",")]
    assert len(keys) >= 12 and max(b - a for a, b in zip(keys, keys[1:])) <= 0.51


def test_prepare_song_is_44k_stereo_wav(video, tmp_path):
    wav = prepare_song(video, tmp_path / "song.wav")
    a = _streams(wav)[0]
    assert a["codec_name"].startswith("pcm") and a["sample_rate"] == "44100" and a["channels"] == 2


def test_thumbnail_written(video, tmp_path):
    jpg = thumbnail(video, 2.0, tmp_path / "t.jpg")
    assert jpg.exists() and jpg.stat().st_size > 0
    assert _streams(jpg)[0]["width"] == 320


def test_motion_scan_len_matches_seconds(video):
    energy = motion_scan(video)
    assert len(energy) == 6 and all(0 <= e <= 1 for e in energy)


def test_motion_scan_static_video_is_low(tmp_path):
    still = tmp_path / "still.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:size=640x360:rate=30:duration=3",
                    "-c:v", "libx264", "-preset", "ultrafast", str(still)], check=True)
    assert max(motion_scan(still)) < 0.05


def test_extract_frames(video, tmp_path):
    frames = extract_frames(video, [0.5, 3.0, 5.5], tmp_path / "frames")
    assert len(frames) == 3 and all(f.exists() and f.stat().st_size > 0 for f in frames)


def _video(path: Path, size: str) -> Path:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration=1",
                    "-c:v", "libx264", "-preset", "ultrafast", str(path)], check=True)
    return path


@pytest.mark.parametrize("size,expected", [("3840x2160", (1920, 1080)), ("1080x1920", (1080, 1920)),
                                           ("2160x3840", (1080, 1920)), ("1280x720", (1280, 720))])
def test_proxy_short_side_is_1080_and_never_upscaled(tmp_path, size, expected):
    proxy = make_proxy(_video(tmp_path / "in.mp4", size), tmp_path / "p.mp4")
    v = _streams(proxy)[0]
    assert (v["width"], v["height"]) == expected


def test_analysis_copy_is_small_360p_2fps_silent_and_same_length(video, tmp_path):
    # what Gemini watches: ~10x less to upload than the 1080p proxy, same timeline (timestamps stay valid)
    proxy = make_proxy(video, tmp_path / "proxy.mp4")
    small = analysis_copy(proxy, tmp_path / "small.mp4")
    v = [s for s in _streams(small) if s["codec_type"] == "video"][0]
    assert min(v["width"], v["height"]) == 360
    assert eval(v["avg_frame_rate"]) == pytest.approx(2, abs=0.1)
    assert not [s for s in _streams(small) if s["codec_type"] == "audio"]
    assert abs(probe_duration(small) - probe_duration(proxy)) < 0.6
    assert small.stat().st_size < proxy.stat().st_size / 4


def test_compress_audio_is_a_small_mp3(video, tmp_path):
    wav = prepare_song(video, tmp_path / "song.wav")
    mp3 = compress_audio(wav, tmp_path / "song.mp3")
    a = _streams(mp3)[0]
    assert a["codec_name"] == "mp3"
    assert mp3.stat().st_size < wav.stat().st_size / 4
    assert abs(probe_duration(mp3) - probe_duration(wav)) < 0.2


def test_judge_copy_keeps_sound_and_is_small(video, tmp_path):
    big = tmp_path / "clip.mp4"
    make_proxy(video, big)  # stands in for a rendered clip (no audio in proxies, so add the song back)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(big), "-i", str(video), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-shortest", str(tmp_path / "clip_a.mp4")], check=True)
    small = judge_copy(tmp_path / "clip_a.mp4", tmp_path / "judge.mp4")
    kinds = {s["codec_type"] for s in _streams(small)}
    assert kinds == {"video", "audio"}
    v = [s for s in _streams(small) if s["codec_type"] == "video"][0]
    assert min(v["width"], v["height"]) == 480
    assert small.stat().st_size < (tmp_path / "clip_a.mp4").stat().st_size / 3


def test_color_samples_follow_the_picture(tmp_path):
    """Mean Y/U/V about every half second; red then green must read as two different colours."""
    import subprocess
    from analysis.media import color_samples
    src = tmp_path / "rg.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                    "color=c=red:s=64x64:r=30:d=2[a];color=c=green:s=64x64:r=30:d=2[b];[a][b]concat=n=2:v=1",
                    "-g", "15", "-pix_fmt", "yuv420p", str(src)], check=True)
    samples = color_samples(src)
    assert len(samples) >= 6 and all(len(c) == 3 for _, c in samples)
    red = [c for t, c in samples if t < 1.5]
    green = [c for t, c in samples if t > 2.5]
    assert red and green
    assert red[0][2] > 200 and green[0][2] < 100  # V (red-difference) high for red, low for green


def test_color_samples_are_8_bit_for_10_bit_footage(tmp_path):
    import subprocess
    from analysis.media import color_samples
    src = tmp_path / "hdr.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                    "color=c=white:s=64x64:r=30:d=1", "-pix_fmt", "yuv420p10le", "-c:v", "libx265", str(src)],
                   check=True)
    assert all(0 <= v <= 255 for _, c in color_samples(src) for v in c)
