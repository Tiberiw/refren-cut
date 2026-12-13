"""Editor server side: save, actions, variants, reset. Lane B's build/validate/render are faked here."""

import json
import threading

import pytest
from fastapi.testclient import TestClient

import config
import edits
import jobs
import main
from models import (CaptionStyle, ClipPlan, ClipView, Moment, PlanSet, Project, SongAnalysis)

PACKS = [("punch", "punchy"), ("flash", "cold"), ("cinematic", "film"), ("minimal", "warm")]


class FakeServices:
    def __init__(self, fixture: dict):
        self.fixture = fixture
        self.built: list[dict] = []
        self.rendered: list[tuple[str, int]] = []
        self.gate: threading.Event | None = None  # when set, renders wait for it

    def build_project(self, *, job_id, clip_id, plan, song, words, shots, footage_durations, vocal_peaks,
                      caption_style, pack, look, seed, ai_pick) -> Project:
        self.built.append({"plan": plan, "pack": pack, "look": look, "seed": seed, "ai_pick": ai_pick})
        d = json.loads(json.dumps(self.fixture))
        d.update(job_id=job_id, clip_id=clip_id, song_start=plan.start, length=plan.length, part=plan.part,
                 style=plan.style, pack=pack, look=look, seed=seed, caption_style=caption_style.model_dump())
        d["meta"].update(reason=plan.reason, tiktok_caption=plan.tiktok_caption, ai_pick=ai_pick)
        d["adjustment"]["contrast"] = 0.33  # the "look" a rebuild would produce
        return Project.model_validate(d)

    def validate_project(self, p: Project, song: SongAnalysis | None = None) -> Project:
        p = p.model_copy(deep=True)
        for s in p.shots:
            s.speed = min(2.0, max(0.5, s.speed))
            s.punch = min(0.15, max(0.0, s.punch))
        return p

    def render_clip(self, p: Project, mp4):
        if self.gate is not None:
            self.gate.wait(5)
        self.rendered.append((p.clip_id, p.version))
        mp4.parent.mkdir(parents=True, exist_ok=True)
        mp4.write_bytes(b"mp4")
        return mp4

    def assign_pack(self, index: int):
        return PACKS[index % 4]


@pytest.fixture
def setup(tmp_path, monkeypatch, sample_project_dict):
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(config, "OUT", tmp_path / "out")
    jobs.reset()
    fake = FakeServices(sample_project_dict)
    monkeypatch.setattr(main, "edit_services", lambda: fake)

    job = jobs.create_job(clip_length=30, caption_style=CaptionStyle(), job_id="fixture")
    job.status = "done"
    out = config.OUT / "fixture"
    an = out / "analysis"
    an.mkdir(parents=True)
    song = SongAnalysis(bpm=120, duration=200, beats=[i * 0.5 for i in range(400)],
                        beat_positions=[i % 4 + 1 for i in range(400)], downbeats=[i * 2.0 for i in range(100)])
    moments = [Moment(start=47.21, part="chorus", lyric="Ține-mă aproape", energy=0.8),
               Moment(start=98.4, part="chorus", lyric="Nu-mi da drumul", energy=0.9),
               Moment(start=20.0, part="verse", lyric="Pe strada noastră", energy=0.5)]
    plans = PlanSet(clips=[ClipPlan(why="w", part="chorus", start=47.21, length=30 if i < 3 else 42, style="normal",
                                    prefer_tags=["crowd"], reason=f"reason {i}", tiktok_caption=f"cap {i}")
                           for i in range(4)])
    (an / "song.json").write_text(song.model_dump_json(), encoding="utf-8")
    (an / "words.json").write_text("[]", encoding="utf-8")
    (an / "shots.json").write_text("[]", encoding="utf-8")
    (an / "moments.json").write_text(json.dumps([m.model_dump() for m in moments]), encoding="utf-8")
    (an / "vocal_peaks.json").write_text("[]", encoding="utf-8")
    (an / "footage_durations.json").write_text('{"clip.mp4": 10.0}', encoding="utf-8")
    (an / "plans.json").write_text(plans.model_dump_json(), encoding="utf-8")
    job.moments = moments
    for i in range(4):
        cid = f"c{i + 1}"
        d = json.loads(json.dumps(sample_project_dict))
        d.update(clip_id=cid, length=30.0 if i < 3 else 42.0, pack=PACKS[i][0], look=PACKS[i][1], seed=i + 1)
        d["meta"]["ai_pick"] = i == 3
        p = Project.model_validate(d)
        (out / cid).mkdir(parents=True)
        for name in ("project.v0.json", "project.json"):
            (out / cid / name).write_text(p.model_dump_json(), encoding="utf-8")
        jobs.add_clip(job, ClipView(clip_id=cid, status="ready", part="chorus", length=p.length, ai_pick=i == 3,
                                    score=7.0 + i, reason=f"reason {i}", tiktok_caption=f"cap {i}",
                                    video_url=f"x/{cid}/clip.mp4?v=0"))
    job.sorted = True
    return {"client": TestClient(main.app), "fake": fake, "job": job, "out": out}


def get_project(c, clip="c1") -> dict:
    r = c.get(f"/jobs/fixture/clips/{clip}/project")
    assert r.status_code == 200, r.text
    return r.json()


# ---------- save ----------

def test_save_increments_version_and_keeps_v0(setup):
    c, out = setup["client"], setup["out"]
    p = get_project(c)
    p["shots"][0]["crop_x"] = 0.2
    r = c.put("/jobs/fixture/clips/c1/project", json=p)
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["version"] == 1
    assert saved["meta"]["edited_by"] == "human"
    assert (out / "c1" / "project.v1.json").exists()
    v0 = json.loads((out / "c1" / "project.v0.json").read_text(encoding="utf-8"))
    assert v0["version"] == 0 and v0["shots"][0]["crop_x"] == 0.42
    assert json.loads((out / "c1" / "project.json").read_text(encoding="utf-8"))["version"] == 1
    p2 = dict(saved)
    assert c.put("/jobs/fixture/clips/c1/project", json=p2).json()["version"] == 2


def test_save_validates_speed_9_to_2(setup):
    c = setup["client"]
    p = get_project(c)
    p["shots"][0]["speed"] = 9
    # pydantic may already refuse 9; either the save clamps it or the API answers 422 — never stores 9
    r = c.put("/jobs/fixture/clips/c1/project", json=p)
    if r.status_code == 200:
        assert r.json()["shots"][0]["speed"] == 2.0
    else:
        assert r.status_code == 422


def test_save_rerenders_and_card_goes_updating_then_ready(setup):
    c, fake, job = setup["client"], setup["fake"], setup["job"]
    fake.gate = threading.Event()
    p = get_project(c)
    c.put("/jobs/fixture/clips/c1/project", json=p)
    assert job.clips["c1"].status == "updating"
    fake.gate.set()
    edits.wait_idle()
    assert job.clips["c1"].status == "ready"
    assert job.clips["c1"].video_url.endswith("c1/clip.mp4?v=1")
    assert fake.rendered == [("c1", 1)]
    assert job.clips["c1"].score == 7.0  # an edit keeps the judge's score


def test_two_quick_saves_render_only_the_latest(setup):
    c, fake = setup["client"], setup["fake"]
    fake.gate = threading.Event()
    p = get_project(c)
    for _ in range(3):
        p = c.put("/jobs/fixture/clips/c1/project", json=p).json()
    fake.gate.set()
    edits.wait_idle()
    assert fake.rendered[-1] == ("c1", 3)
    assert ("c1", 2) not in fake.rendered
    assert setup["job"].clips["c1"].video_url.endswith("?v=3")


def test_a_saved_clip_is_marked_edited_with_its_version(setup):
    c, job = setup["client"], setup["job"]
    assert job.clips["c1"].edited is False and job.clips["c1"].version == 0
    c.put("/jobs/fixture/clips/c1/project", json=get_project(c))
    edits.wait_idle()
    view = c.get("/jobs/fixture").json()["clips"]
    c1 = next(x for x in view if x["clip_id"] == "c1")
    assert c1["edited"] is True and c1["version"] == 1


def test_saves_on_several_clips_render_one_at_a_time(setup):
    """The render service queues renders; each request may wait only so long (render.TIMEOUT), so re-renders
    go to it one by one instead of all waiting in its queue at once."""
    c, fake = setup["client"], setup["fake"]
    active, peak = [0], [0]
    lock = threading.Lock()
    real = fake.render_clip

    def counting(p, mp4):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        import time
        time.sleep(0.05)
        with lock:
            active[0] -= 1
        return real(p, mp4)

    fake.render_clip = counting
    for cid in ("c1", "c2", "c3", "c4"):
        assert c.put(f"/jobs/fixture/clips/{cid}/project", json=get_project(c, cid)).status_code == 200
    edits.wait_idle()
    assert len(fake.rendered) == 4
    assert peak[0] == 1


def test_save_rejects_a_project_for_another_clip(setup):
    c = setup["client"]
    p = get_project(c)
    assert c.put("/jobs/fixture/clips/c2/project", json=p).status_code == 400


# ---------- actions ----------

def test_move_moment_snaps_to_a_moment_start(setup):
    c, fake = setup["client"], setup["fake"]
    r = c.post("/jobs/fixture/clips/c1/actions/move_moment", json={"value": 97.0})
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["song_start"] == 98.4
    assert fake.built[-1]["plan"].start == 98.4
    assert p["version"] == 0  # not saved
    assert json.loads((setup["out"] / "c1" / "project.json").read_text(encoding="utf-8"))["song_start"] == 47.21


def test_set_length_clamps_user_clip_to_40_and_allows_45_on_ai_pick(setup):
    c = setup["client"]
    assert c.post("/jobs/fixture/clips/c1/actions/set_length", json={"value": 45}).json()["length"] == 40
    assert c.post("/jobs/fixture/clips/c4/actions/set_length", json={"value": 45}).json()["length"] == 45
    assert c.post("/jobs/fixture/clips/c4/actions/set_length", json={"value": 80}).json()["length"] == 50


def test_set_style_keeps_caption_style_look_pack_and_surviving_crops(setup):
    c, out = setup["client"], setup["out"]
    p = get_project(c)
    p["caption_style"] = {"font": "Anton", "highlight": "#39FF14", "text": "#FFFFFF", "outline": "#000000"}
    p["adjustment"]["contrast"] = -0.2
    p["shots"][0]["crop_x"] = 0.1
    c.put("/jobs/fixture/clips/c1/project", json=p)
    r = c.post("/jobs/fixture/clips/c1/actions/set_style", json={"value": "hype"}).json()
    assert r["style"] == "hype"
    assert r["caption_style"]["font"] == "Anton"
    assert r["adjustment"]["contrast"] == -0.2
    assert r["pack"] == "punch" and r["look"] == "punchy"
    assert r["shots"][0]["crop_x"] == 0.1  # same shot_ref survived the rebuild → keeps its crop
    assert r["version"] == 1  # the version it was built from; Save bumps it


def test_actions_reject_bad_values(setup):
    c = setup["client"]
    assert c.post("/jobs/fixture/clips/c1/actions/set_style", json={"value": "wild"}).status_code == 422
    assert c.post("/jobs/fixture/clips/c1/actions/set_length", json={"value": "long"}).status_code == 422
    assert c.post("/jobs/fixture/clips/c1/actions/teleport", json={"value": 1}).status_code == 404
    assert c.post("/jobs/fixture/clips/c9/actions/set_length", json={"value": 30}).status_code == 404


def test_reset_returns_v0(setup):
    c = setup["client"]
    p = get_project(c)
    p["shots"][0]["crop_x"] = 0.1
    c.put("/jobs/fixture/clips/c1/project", json=p)
    r = c.post("/jobs/fixture/clips/c1/actions/reset", json={"value": None}).json()
    assert r["shots"][0]["crop_x"] == 0.42
    assert r["version"] == 1  # content of v0, saved on top of the current version when the user saves


def test_set_pack_rebuilds_with_the_new_pack_and_keeps_look(setup):
    c, fake = setup["client"], setup["fake"]
    r = c.post("/jobs/fixture/clips/c1/actions/set_pack", json={"value": "cinematic"})
    assert r.status_code == 200, r.text
    assert fake.built[-1]["pack"] == "cinematic"
    assert r.json()["pack"] == "cinematic" and r.json()["look"] == "punchy"
    assert c.post("/jobs/fixture/clips/c1/actions/set_pack", json={"value": "disco"}).status_code == 422


def test_restore_saves_an_old_version_as_a_new_one(setup):
    c, out = setup["client"], setup["out"]
    p = get_project(c)
    p["shots"][0]["crop_x"] = 0.2
    c.put("/jobs/fixture/clips/c1/project", json=p)            # v1
    p = get_project(c)
    p["shots"][0]["crop_x"] = 0.9
    c.put("/jobs/fixture/clips/c1/project", json=p)            # v2
    r = c.post("/jobs/fixture/clips/c1/actions/restore", json={"value": 1})
    assert r.status_code == 200, r.text
    assert r.json()["version"] == 3 and r.json()["shots"][0]["crop_x"] == 0.2
    assert json.loads((out / "c1" / "project.json").read_text(encoding="utf-8"))["version"] == 3
    edits.wait_idle()
    assert ("c1", 3) in setup["fake"].rendered


def test_restore_missing_version_is_409_and_bad_value_422(setup):
    c = setup["client"]
    assert c.post("/jobs/fixture/clips/c1/actions/restore", json={"value": 7}).status_code == 409
    assert c.post("/jobs/fixture/clips/c1/actions/restore", json={"value": "x"}).status_code == 422


# ---------- variants ----------

def test_variant_differs_in_pack_look_and_moment_and_sits_after_original(setup):
    c, fake, job = setup["client"], setup["fake"], setup["job"]
    r = c.post("/jobs/fixture/clips/c1/variant")
    assert r.status_code == 200, r.text
    vid = r.json()["clip_id"]
    assert vid == "c1-v1"
    edits.wait_idle()
    order = [cv.clip_id for cv in jobs.view(job).clips]
    assert order.index(vid) == order.index("c1") + 1
    card = job.clips[vid]
    assert card.variant_of == "c1" and card.score is None and card.status == "ready" and not card.ai_pick
    v = Project.model_validate_json((setup["out"] / vid / "project.json").read_text(encoding="utf-8"))
    original = Project.model_validate_json((setup["out"] / "c1" / "project.json").read_text(encoding="utf-8"))
    assert (v.pack, v.look) != (original.pack, original.look)
    assert v.song_start != original.song_start
    assert v.seed != original.seed
    assert v.meta.variant_of == "c1" and v.meta.score is None
    assert (setup["out"] / vid / "project.v0.json").exists()
    assert ("c1-v1", 0) in fake.rendered
    assert c.post("/jobs/fixture/clips/c1/variant").json()["clip_id"] == "c1-v2"


def test_get_project_unknown_clip_is_404(setup):
    assert setup["client"].get("/jobs/fixture/clips/nope/project").status_code == 404
    assert setup["client"].get("/jobs/nojob/clips/c1/project").status_code == 404
