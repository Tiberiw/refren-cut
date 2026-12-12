"""Integration test: needs the render service running (npm run start -w services/render) and ffmpeg."""

import json
import subprocess
from pathlib import Path

import httpx
import pytest

import config
import render
from models import Project
from render import RenderError, render_clip

FIXTURES = Path(__file__).parent / "fixtures"


def _probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def test_render_client_raises_clear_error_when_service_down(monkeypatch, tmp_path, sample_project_dict):
    def refuse(url, json, timeout):
        raise httpx.ConnectError("connection refused")
    monkeypatch.setattr(render.httpx, "post", refuse)
    with pytest.raises(RenderError, match="Render service"):
        render_clip(Project.model_validate(sample_project_dict), tmp_path / "clip.mp4")


def test_render_client_raises_service_error(monkeypatch, tmp_path, sample_project_dict):
    def fake_post(url, json, timeout):
        return httpx.Response(500, json={"ok": False, "error": "boom"}, request=httpx.Request("POST", url))
    monkeypatch.setattr(render.httpx, "post", fake_post)
    with pytest.raises(RenderError, match="boom"):
        render_clip(Project.model_validate(sample_project_dict), tmp_path / "clip.mp4")


def test_render_client_renames_tmp_on_success(monkeypatch, tmp_path, sample_project_dict):
    seen = {}

    def fake_post(url, json, timeout):
        seen.update(json)
        Path(json["outPath"]).write_bytes(b"mp4")
        return httpx.Response(200, json={"ok": True, "ms": 5}, request=httpx.Request("POST", url))
    monkeypatch.setattr(render.httpx, "post", fake_post)
    out = render_clip(Project.model_validate(sample_project_dict), tmp_path / "clip.mp4")
    assert out == tmp_path / "clip.mp4" and out.read_bytes() == b"mp4"
    assert not (tmp_path / "clip.tmp.mp4").exists()
    assert seen["assetBase"].endswith("/files/fixture") and seen["fontBase"].endswith("/fonts")
    assert seen["outPath"].endswith("clip.tmp.mp4")


@pytest.mark.render
def test_render_fixture_project_makes_mp4(tmp_path, sample_project_dict):
    """Renders the fixture project; its assets must be at out/fixture/ and served by the API on :8000."""
    job_dir = config.OUT / "fixture"
    if not (job_dir / "proxies" / "clip.mp4").exists():
        (job_dir / "proxies").mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=10",
                        "-c:v", "libx264", "-g", "15", "-an", str(job_dir / "proxies" / "clip.mp4")], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=60",
                        "-ac", "2", "-ar", "44100", str(job_dir / "song.wav")], check=True)
    project = Project.model_validate(sample_project_dict)
    out = render_clip(project, tmp_path / "clip.mp4")
    info = _probe(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1080, 1920) and v["r_frame_rate"] == "30/1"
    assert any(s["codec_type"] == "audio" for s in info["streams"])
    assert abs(float(info["format"]["duration"]) - project.length) < 0.1
