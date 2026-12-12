"""Song structure: allin1 on Replicate (beats, downbeats, sections), librosa fallback, waveform peaks."""

import json
import logging
from pathlib import Path

import httpx
import librosa
import numpy as np
import replicate
import soundfile as sf

from models import Section, SongAnalysis

log = logging.getLogger(__name__)

ALLIN1_MODEL = (
    "sakemin/all-in-one-music-structure-analyzer:"
    "001b4137be6ac67bdc28cb5cffacf128b874f530258d033de23121e785cb7290"
)

# allin1 marks the very start and end of the file with zero-content segments; they are not song parts.
_SKIP_LABELS = {"start", "end"}


def _duration(wav: Path) -> float:
    return float(sf.info(str(wav)).duration)


def parse_allin1(raw: dict, duration: float) -> SongAnalysis:
    sections = [
        Section(start=float(s["start"]), end=float(s["end"]), label=str(s["label"]))
        for s in raw.get("segments", [])
        if s["label"] not in _SKIP_LABELS and float(s["end"]) > float(s["start"])
    ]
    return SongAnalysis(
        bpm=float(raw["bpm"]),
        duration=duration,
        beats=[float(b) for b in raw["beats"]],
        beat_positions=[int(p) for p in raw["beat_positions"]],
        downbeats=[float(d) for d in raw["downbeats"]],
        sections=sections,
    )


def _read_output(item) -> bytes:
    """Replicate returns FileOutput objects (with .read()) or plain URLs."""
    if hasattr(item, "read"):
        return item.read()
    r = httpx.get(str(item), timeout=60, follow_redirects=True)
    r.raise_for_status()
    return r.content


def _url(item) -> str:
    return str(getattr(item, "url", item))


def _call_allin1(wav: Path) -> dict:
    with open(wav, "rb") as f:
        output = replicate.run(ALLIN1_MODEL, input={"music_input": f})
    items = output if isinstance(output, list) else [output]
    for item in items:
        if _url(item).split("?")[0].endswith(".json"):
            return json.loads(_read_output(item))
    raise RuntimeError(f"allin1 returned no JSON file (got {[_url(i) for i in items]})")


def analyse_song(wav: Path, debug_dir: Path) -> SongAnalysis:
    """allin1 via Replicate, cached in out/<job>/analysis/song.json. Raises when allin1 fails: the pipeline
    then uses analyse_song_fallback and says so in the job log (and never caches the fallback)."""
    cache = debug_dir.parent / "analysis" / "song.json"
    if cache.exists():
        return SongAnalysis.model_validate_json(cache.read_text(encoding="utf-8"))
    debug_dir.mkdir(parents=True, exist_ok=True)
    try:  # upload an MP3 (~7x smaller than the WAV); timings are the same
        from analysis.media import compress_audio
        upload = compress_audio(wav, debug_dir / "allin1_upload.mp3")
    except Exception:  # noqa: BLE001 — no ffmpeg etc.: send the WAV
        upload = wav
    raw = _call_allin1(upload)
    (debug_dir / "allin1_raw.json").write_text(json.dumps(raw), encoding="utf-8")
    song = parse_allin1(raw, _duration(wav))
    song = song.model_copy(update={"peaks": waveform_peaks(wav)})
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(song.model_dump_json(), encoding="utf-8")
    return song


def analyse_song_fallback(wav: Path) -> SongAnalysis:
    """librosa beats; downbeats = every 4th beat, starting at the phase with the strongest onsets."""
    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, frames = librosa.beat.beat_track(onset_envelope=onset, sr=sr)
    beats = [float(t) for t in librosa.frames_to_time(frames, sr=sr)]
    phase = 0
    if len(frames) >= 4:
        strength = [float(np.sum(onset[frames[p::4]])) for p in range(4)]
        phase = int(np.argmax(strength))
    positions = [((i - phase) % 4) + 1 for i in range(len(beats))]
    downbeats = [b for b, p in zip(beats, positions) if p == 1]
    return SongAnalysis(
        bpm=float(np.atleast_1d(tempo)[0]),
        duration=len(y) / sr,
        beats=beats,
        beat_positions=positions,
        downbeats=downbeats,
        sections=[],
    )


def waveform_peaks(wav: Path, n: int = 800) -> list[float]:
    """Max absolute amplitude in n equal chunks, normalised to 0–1."""
    y, _ = librosa.load(str(wav), sr=8000, mono=True)
    if len(y) == 0:
        return [0.0] * n
    chunks = np.array_split(np.abs(y), n)
    peaks = np.array([c.max() if len(c) else 0.0 for c in chunks])
    top = peaks.max()
    return [float(p) for p in (peaks / top if top > 0 else peaks)]


HAT_MIN_HZ = 6000.0  # hi-hats and other bright percussion live above this


def hat_onsets(wav: Path) -> list[tuple[float, float]]:
    """Hi-hat (bright percussion) hits: (time in s, strength 0-1). Onsets of the spectrum above HAT_MIN_HZ,
    so kick, bass and most of the voice don't count. Used to place fast cuts on the hats."""
    import librosa
    import numpy as np

    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    hop = 256
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
    hf = S[freqs >= HAT_MIN_HZ]
    env = librosa.onset.onset_strength(S=librosa.amplitude_to_db(hf, ref=np.max), sr=sr, hop_length=hop)
    if env.max() <= 0:
        return []
    env = env / env.max()
    frames = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop, backtrack=False,
                                        delta=0.15, wait=2)
    times = librosa.frames_to_time(frames, sr=sr, hop_length=hop)
    return [(round(float(t), 3), round(float(env[f]), 3)) for t, f in zip(times, frames)]
