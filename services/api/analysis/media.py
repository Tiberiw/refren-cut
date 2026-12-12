"""ffmpeg helpers: probe, proxies, song WAV, thumbnails, frames, motion scan.

Paths are always passed as separate arguments, never inside filter strings (Windows paths break filters).
"""

import json
import re
import subprocess
from pathlib import Path

_FF = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]

# Mean luma difference between consecutive frames (0–255) that counts as "full motion".
_MOTION_FULL_SCALE = 30.0


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(args, check=True, capture_output=True, text=True)


def probe_duration(path: Path) -> float:
    out = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)]).stdout
    return float(json.loads(out)["format"]["duration"])


def make_proxy(src: Path, dst: Path) -> Path:
    """Full-length editing proxy: 1080 px on the SHORT side (never upscaled), H.264, keyframe every 0.5 s, no audio.

    Short side, not long side: clips crop 9:16 out of landscape footage, so a 1080 px long side would leave
    a ~340 px wide crop upscaled 3x.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    scale = "scale='if(gt(iw,ih),-2,min(1080,iw))':'if(gt(iw,ih),min(1080,ih),-2)'"
    _run(_FF + ["-i", str(src), "-vf", f"{scale},fps=30", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-g", "15", "-keyint_min", "15", "-sc_threshold", "0",
                "-movflags", "+faststart", str(dst)])
    return dst


def analysis_copy(src: Path, dst: Path) -> Path:
    """What Gemini watches: 360 px on the short side, 2 fps, silent, small. Same timeline as `src`, so the shot
    times Gemini gives apply to the proxy. Gemini samples ~1 frame/s anyway; ~10x less to upload than a proxy."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    scale = "scale='if(gt(iw,ih),-2,min(360,iw))':'if(gt(iw,ih),min(360,ih),-2)'"
    _run(_FF + ["-i", str(src), "-vf", f"{scale},fps=2", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", str(dst)])
    return dst


def judge_copy(src: Path, dst: Path) -> Path:
    """What the judge watches: the rendered clip at 480 px on the short side, 5 fps, with its sound (the judge checks
    the hook and lip sync). A few MB instead of ~65 MB."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    scale = "scale='if(gt(iw,ih),-2,min(480,iw))':'if(gt(iw,ih),min(480,ih),-2)'"
    _run(_FF + ["-i", str(src), "-vf", f"{scale},fps=5",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst)])
    return dst


def compress_audio(src: Path, dst_mp3: Path) -> Path:
    """192 kbps MP3 for uploads (allin1, ElevenLabs): ~7x smaller than the WAV, same timing."""
    dst_mp3.parent.mkdir(parents=True, exist_ok=True)
    _run(_FF + ["-i", str(src), "-vn", "-c:a", "libmp3lame", "-b:a", "192k", str(dst_mp3)])
    return dst_mp3


def prepare_song(src: Path, dst_wav: Path) -> Path:
    """Any audio (or video with audio) → 44.1 kHz stereo 16-bit WAV."""
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    _run(_FF + ["-i", str(src), "-vn", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(dst_wav)])
    return dst_wav


def thumbnail(src: Path, t: float, dst: Path) -> Path:
    """320 px wide JPEG of the frame at `t` seconds."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    _run(_FF + ["-ss", f"{max(0.0, t):.3f}", "-i", str(src), "-frames:v", "1",
                "-vf", "scale=320:-2", "-q:v", "4", str(dst)])
    return dst


def extract_frames(src: Path, times: list[float], dst_dir: Path) -> list[Path]:
    """One full-size JPEG per time, named frame_<n>.jpg."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for i, t in enumerate(times):
        p = dst_dir / f"frame_{i:03d}.jpg"
        _run(_FF + ["-ss", f"{max(0.0, t):.3f}", "-i", str(src), "-frames:v", "1", "-q:v", "3", str(p)])
        out.append(p)
    return out


_YAVG = re.compile(r"pts_time:([\d.]+).*?lavfi\.signalstats\.YAVG=([\d.]+)", re.S)


def motion_scan(src: Path) -> list[float]:
    """Motion energy per second (0–1): mean luma difference between consecutive frames."""
    duration = probe_duration(src)
    n = max(1, round(duration))
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-an",
         "-vf", "fps=10,scale=160:-2,format=gray,tblend=all_mode=difference,signalstats,"
                "metadata=print:key=lavfi.signalstats.YAVG",
         "-f", "null", "-"],
        check=True, capture_output=True, text=True,
    )
    sums, counts = [0.0] * n, [0] * n
    # metadata=print writes "frame:N pts:P pts_time:T" then "lavfi.signalstats.YAVG=V" lines to stderr
    for t, yavg in _YAVG.findall(proc.stderr):
        i = min(n - 1, int(float(t)))
        sums[i] += float(yavg)
        counts[i] += 1
    return [min(1.0, (s / c) / _MOTION_FULL_SCALE) if c else 0.0 for s, c in zip(sums, counts)]



_COLOR = re.compile(r"pts_time:([\d.]+).*?lavfi\.signalstats\.YAVG=([\d.]+).*?lavfi\.signalstats\.UAVG=([\d.]+)"
                    r".*?lavfi\.signalstats\.VAVG=([\d.]+)", re.S)


def color_samples(src: Path) -> list[tuple[float, tuple[float, float, float]]]:
    """Mean colour (Y, U, V, 0-255) at every keyframe: about every 0.5 s on proxies, every 1-2 s on phone
    footage. Decodes keyframes only, so it is quick even on 4K. Always 8-bit
    (10-bit HDR phone video is converted first). Used to colour-match consecutive shots."""
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-skip_frame", "nokey", "-i", str(src), "-an",
         "-vf", "scale=64:-2,format=yuv420p,signalstats,metadata=print", "-fps_mode", "passthrough", "-f", "null", "-"],
        check=True, capture_output=True, text=True,
    )
    return [(float(t), (float(y), float(u), float(v))) for t, y, u, v in _COLOR.findall(proc.stderr)]
