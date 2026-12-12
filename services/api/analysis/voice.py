"""ElevenLabs: vocal isolation and forced alignment of the given lyrics; vocal peaks from the vocals."""

from pathlib import Path

import httpx
import librosa
import numpy as np

import config
import lyrics as lyrics_mod
from models import WordTiming

API = "https://api.elevenlabs.io/v1"
TIMEOUT = httpx.Timeout(300.0, connect=15.0)


class VoiceError(RuntimeError):
    pass


def _client(client: httpx.Client | None) -> httpx.Client:
    return client or httpx.Client(timeout=TIMEOUT)


def _headers() -> dict[str, str]:
    return {"xi-api-key": config.ELEVENLABS_API_KEY}


def compress_audio(src: Path, dst: Path) -> Path:
    from analysis.media import compress_audio as compress  # lane B's ffmpeg helper, imported lazily
    return compress(src, dst)


def _upload_copy(wav: Path, dst: Path) -> tuple[Path, str]:
    """An MP3 to upload instead of the WAV (~7x less on slow venue wifi); the WAV if that fails."""
    try:
        return compress_audio(wav, dst.with_name(f"{dst.stem}.upload.mp3")), "audio/mpeg"
    except Exception:  # noqa: BLE001 — no ffmpeg etc.: send the WAV
        return wav, "audio/wav"


def isolate_vocals(wav: Path, dst: Path, client: httpx.Client | None = None) -> Path:
    """Isolated vocals written to `dst`. Any failure returns the original song instead."""
    try:
        upload, mime = _upload_copy(wav, dst)
        with upload.open("rb") as f:
            r = _client(client).post(f"{API}/audio-isolation", headers=_headers(),
                                     files={"audio": (upload.name, f, mime)})
        r.raise_for_status()
        dst.write_bytes(r.content)
        return dst
    except (httpx.HTTPError, OSError):
        return wav


def align_words(audio: Path, lyrics_text: str, client: httpx.Client | None = None) -> list[WordTiming]:
    """Time every sung word of the given lyrics. Each word keeps the given spelling and its line index,
    so a repeated chorus gets its own timings each time."""
    sung = lyrics_mod.lines(lyrics_text)
    tokens = [(word, i) for i, line in enumerate(sung) for word in line.split()]
    try:
        with audio.open("rb") as f:
            r = _client(client).post(f"{API}/forced-alignment", headers=_headers(),
                                     files={"file": (audio.name, f)}, data={"text": "\n".join(sung)})
        r.raise_for_status()
        aligned = [w for w in r.json().get("words", []) if w.get("text", "").strip()]
    except (httpx.HTTPError, OSError, ValueError) as e:
        raise VoiceError(f"Lyric timing failed: {e}") from e
    if not aligned:
        raise VoiceError("Lyric timing failed: no words came back")

    out = []
    for k, w in enumerate(aligned):
        word, line = tokens[k] if k < len(tokens) else (w["text"].strip(), tokens[-1][1] if tokens else 0)
        out.append(WordTiming(w=word, start=float(w["start"]), end=float(w["end"]), line=line))
    return out


def vocal_peaks(vocals: Path, min_gap: float = 0.5) -> list[float]:
    """Times of sharp loudness peaks (vocal shouts): RMS at 20 ms hops above mean + 2·std, >= min_gap apart."""
    y, sr = librosa.load(vocals, sr=22050, mono=True)
    hop = int(sr * 0.02)
    rms = librosa.feature.rms(y=y, frame_length=hop * 2, hop_length=hop)[0]
    if rms.size == 0:
        return []
    threshold = rms.mean() + 2 * rms.std()
    peaks: list[float] = []
    above = np.flatnonzero(rms > threshold)
    # one peak per burst: the loudest frame of each run of frames above the threshold
    runs = np.split(above, np.flatnonzero(np.diff(above) > 1) + 1) if above.size else []
    for run in runs:
        t = float(librosa.frames_to_time(run[np.argmax(rms[run])], sr=sr, hop_length=hop))
        if not peaks or t - peaks[-1] >= min_gap:
            peaks.append(round(t, 3))
    return peaks
