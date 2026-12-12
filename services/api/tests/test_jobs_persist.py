import config
import jobs
from models import CaptionStyle, ClipView


def test_finished_job_survives_an_api_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUT", tmp_path)
    jobs.reset()
    job = jobs.create_job(clip_length=30, caption_style=CaptionStyle())
    jobs.add_clip(job, ClipView(clip_id="c1", status="ready", part="chorus", length=30.0, ai_pick=False))
    job.status = "done"
    jobs.save(job)
    jobs.reset()  # what a restart does to the in-memory store
    back = jobs.get(job.id)
    assert back is not None and back.status == "done" and list(back.clips) == ["c1"]
    assert jobs.view(back).clips[0].status == "ready"


def test_a_clip_caught_mid_render_comes_back_ready_or_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUT", tmp_path)
    jobs.reset()
    job = jobs.create_job(clip_length=30, caption_style=CaptionStyle())
    jobs.add_clip(job, ClipView(clip_id="c1", status="updating", part="chorus", length=30.0, ai_pick=False))
    jobs.add_clip(job, ClipView(clip_id="c2", status="updating", part="verse", length=30.0, ai_pick=False))
    (tmp_path / job.id / "c1").mkdir(parents=True)
    (tmp_path / job.id / "c1" / "clip.mp4").write_bytes(b"x")
    job.status = "done"
    jobs.save(job)
    jobs.reset()
    back = jobs.get(job.id)
    assert back.clips["c1"].status == "ready" and back.clips["c2"].status == "failed"


def test_unknown_job_is_still_none(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUT", tmp_path)
    jobs.reset()
    assert jobs.get("nope1234") is None
