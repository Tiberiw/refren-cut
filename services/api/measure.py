"""Measures a video with code, not an LLM: exact cut times (PySceneDetect at full frame rate), beats (librosa),
the share of cuts on a beat and when the hook lands (loudness). Same ruler for benchmark TikToks and for our own
rendered clips. Checked by hand against TikToks from the benchmark (docs/superpowers/plans/2026-12-12-tiktok-benchmark.md)."""

import subprocess
import tempfile
from pathlib import Path

from models import Measures

CONTENT_THRESHOLD = 27.0     # PySceneDetect's default; right for normal footage
DARK_THRESHOLD = 8.0         # dark videos change little between shots
DARK_LUMA = 50               # mean brightness (0-255) below which a video counts as dark
MIN_SHOT_FRAMES = 8          # ~0.27 s at 30 fps: flashes and duplicated frames aren't cuts
ON_BEAT_S = 0.1              # a cut within this of a beat counts as on the beat
HOOK_LEVEL = 0.7             # the hook = first time the loudness reaches this share of its peak
HOP_S = 0.05


def on_beat_share(cuts: list[float], beats: list[float]) -> float | None:
    if not cuts or not beats:
        return None
    hits = sum(any(abs(c - b) <= ON_BEAT_S for b in beats) for c in cuts)
    return round(hits / len(cuts), 3)


def hook_time(rms: list[float], hop_s: float = HOP_S, level: float = HOOK_LEVEL) -> float | None:
    peak = max(rms, default=0)
    if peak <= 0:
        return None
    return round(next(i for i, v in enumerate(rms) if v >= level * peak) * hop_s, 2)


def mean_luma(mp4: Path, samples: int = 12) -> float:
    import cv2

    cap = cv2.VideoCapture(str(mp4))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    values = []
    for i in range(samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * (i + 0.5) / samples))
        ok, frame = cap.read()
        if ok:
            values.append(float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean()))
    cap.release()
    return sum(values) / len(values) if values else 255.0


def cut_times(mp4: Path) -> list[float]:
    from scenedetect import ContentDetector, detect

    threshold = DARK_THRESHOLD if mean_luma(mp4) < DARK_LUMA else CONTENT_THRESHOLD
    scenes = detect(str(mp4), ContentDetector(threshold=threshold, min_scene_len=MIN_SHOT_FRAMES))
    return [round(start.seconds, 3) for start, _ in scenes[1:]]


def _audio(mp4: Path) -> tuple[list[float], list[float], float]:
    """(beat times, loudness every HOP_S, duration) from the video's sound."""
    import librosa
    import numpy as np

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vn", "-ac", "1", "-ar", "22050",
                        str(wav)], check=True, capture_output=True, timeout=120)
        y, sr = librosa.load(wav, sr=22050, mono=True)
    duration = len(y) / sr
    if not y.size or float(np.max(np.abs(y))) == 0:
        return [], [], duration
    hop = int(sr * HOP_S)
    rms = librosa.feature.rms(y=y, frame_length=hop * 2, hop_length=hop)[0].tolist()
    _, frames = librosa.beat.beat_track(y=y, sr=sr)
    beats = librosa.frames_to_time(frames, sr=sr).tolist()
    return beats, rms, duration


def measure(mp4: Path) -> Measures | None:
    """None if the file can't be read."""
    if not mp4.is_file():
        return None
    try:
        cuts = cut_times(mp4)
        beats, rms, duration = _audio(mp4)
    except Exception:  # noqa: BLE001 — a broken download is just an unmeasured video
        return None
    if duration <= 0:
        return None
    return Measures(duration=round(duration, 2), cuts=len(cuts), cuts_per_s=round(len(cuts) / duration, 3),
                    on_beat=on_beat_share(cuts, beats), hook_s=hook_time(rms))
