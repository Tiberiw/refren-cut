import json

import httpx
import numpy as np
import pytest
import soundfile as sf

from analysis import voice

LYRICS = "[Refren]\nȚine-mă aproape\nTonight we dance\n\nȚine-mă aproape (x2)"


def alignment_response() -> dict:
    # Shape of ElevenLabs /v1/forced-alignment: words in sung order (spacing entries may appear).
    words = [("Ține-mă", 1.0, 1.4), (" ", 1.4, 1.45), ("aproape", 1.45, 2.0),
             ("Tonight", 3.0, 3.3), ("we", 3.3, 3.4), ("dance", 3.4, 3.9),
             ("Ține-mă", 10.0, 10.4), ("aproape", 10.45, 11.0)]
    return {"characters": [], "words": [{"text": t, "start": s, "end": e, "loss": 0.1} for t, s, e in words],
            "loss": 0.1}


def client_returning(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def wav(tmp_path):
    p = tmp_path / "song.wav"
    sf.write(p, np.zeros(22050, dtype="float32"), 22050)
    return p


def test_align_words_maps_words_to_lines(wav):
    sent = {}

    def handler(req: httpx.Request) -> httpx.Response:
        sent["url"] = str(req.url)
        sent["body"] = req.content
        return httpx.Response(200, json=alignment_response())

    words = voice.align_words(wav, LYRICS, client=client_returning(handler))
    assert sent["url"].endswith("/v1/forced-alignment")
    assert "[Refren]".encode() not in sent["body"]           # labels stripped before sending
    assert [w.w for w in words] == ["Ține-mă", "aproape", "Tonight", "we", "dance", "Ține-mă", "aproape"]
    assert [w.line for w in words] == [0, 0, 1, 1, 1, 2, 2]


def test_repeated_lines_timed_separately(wav):
    words = voice.align_words(wav, LYRICS, client=client_returning(
        lambda r: httpx.Response(200, json=alignment_response())))
    firsts = [w for w in words if w.w == "Ține-mă"]
    assert len(firsts) == 2 and firsts[0].start < firsts[1].start


def test_align_keeps_given_spelling(wav):
    resp = alignment_response()
    resp["words"][0]["text"] = "Tine-ma"                     # service returns a different spelling
    words = voice.align_words(wav, LYRICS, client=client_returning(lambda r: httpx.Response(200, json=resp)))
    assert words[0].w == "Ține-mă"


def test_alignment_failure_raises_clear_error(wav):
    with pytest.raises(voice.VoiceError, match="Lyric timing failed"):
        voice.align_words(wav, LYRICS, client=client_returning(lambda r: httpx.Response(500, text="boom")))


def test_isolate_vocals_writes_audio(wav, tmp_path):
    dst = tmp_path / "vocals.mp3"
    out = voice.isolate_vocals(wav, dst, client=client_returning(lambda r: httpx.Response(200, content=b"ID3abc")))
    assert out == dst and dst.read_bytes() == b"ID3abc"


def test_isolate_vocals_failure_returns_original(wav, tmp_path):
    out = voice.isolate_vocals(wav, tmp_path / "v.mp3",
                               client=client_returning(lambda r: httpx.Response(429, text="quota")))
    assert out == wav


def test_vocal_peaks_finds_bursts(tmp_path):
    sr = 22050
    y = np.random.default_rng(0).normal(0, 0.005, sr * 5).astype("float32")
    for t in (1.0, 3.0):
        i = int(t * sr)
        y[i:i + int(0.1 * sr)] += np.sin(np.linspace(0, 2000, int(0.1 * sr))).astype("float32") * 0.8
    p = tmp_path / "v.wav"
    sf.write(p, y, sr)
    peaks = voice.vocal_peaks(p)
    assert len(peaks) == 2
    assert abs(peaks[0] - 1.05) < 0.1 and abs(peaks[1] - 3.05) < 0.1


def test_isolate_vocals_uploads_an_mp3_not_the_wav(wav, tmp_path, monkeypatch):
    sent = {}

    def handler(r):
        sent["body"] = r.content
        return httpx.Response(200, content=b"ID3abc")

    def fake_compress(src, dst):
        dst.write_bytes(b"ID3small")
        return dst

    monkeypatch.setattr(voice, "compress_audio", fake_compress)
    voice.isolate_vocals(wav, tmp_path / "vocals.mp3", client=client_returning(handler))
    assert b".mp3" in sent["body"] and b"ID3small" in sent["body"] and b"RIFF" not in sent["body"]
