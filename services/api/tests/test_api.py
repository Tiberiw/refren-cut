import json

import pytest
from fastapi.testclient import TestClient

import config
import jobs
import main


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(config, "OUT", tmp_path / "out")
    monkeypatch.setattr(config, "LIBRARY", tmp_path / "library")
    return tmp_path


@pytest.fixture
def client(paths, monkeypatch):
    jobs.reset()

    async def no_pipeline(job):
        return None

    monkeypatch.setattr(main, "start_pipeline", no_pipeline)
    return TestClient(main.app)


def post_job(client, *, song=("song.wav", b"RIFF"), lyrics="Ține-mă aproape\nTonight we dance",
             footage=(("clip.mp4", b"\x00"),), clip_length=30, caption_style=None, data=None):
    files = [("song", (song[0], song[1]))] if song else []
    files += [("footage", (name, body)) for name, body in footage]
    form = {"clip_length": str(clip_length)}
    if lyrics is not None:
        form["lyrics"] = lyrics
    if caption_style is not None:
        form["caption_style"] = caption_style
    form.update(data or {})
    return client.post("/jobs", data=form, files=files)


def test_create_job_saves_inputs_and_returns_id(client, paths):
    r = post_job(client)
    assert r.status_code == 200
    jid = r.json()["job_id"]
    d = paths / "data" / jid
    assert (d / "song.wav").read_bytes() == b"RIFF"
    assert (d / "lyrics.txt").read_text(encoding="utf-8").startswith("Ține-mă")
    assert (d / "footage" / "clip.mp4").exists()


def test_accepts_mov_footage(client):
    assert post_job(client, footage=(("IMG_0001.MOV", b"\x00"),)).status_code == 200


def test_rejects_wrong_song_type(client):
    r = post_job(client, song=("a.flac", b"x"))
    assert r.status_code == 400
    assert "song" in r.json()["detail"].lower()


def test_rejects_wrong_footage_type(client):
    r = post_job(client, footage=(("a.avi", b"x"),))
    assert r.status_code == 400
    assert "footage" in r.json()["detail"].lower()


def test_rejects_empty_lyrics(client):
    assert post_job(client, lyrics="   ").status_code == 400


def test_rejects_clip_length_outside_20_40(client):
    assert post_job(client, clip_length=45).status_code == 422
    assert post_job(client, clip_length=15).status_code == 422


def test_rejects_unknown_font(client):
    r = post_job(client, caption_style='{"font": "Comic Sans"}')
    assert r.status_code == 422
    assert "Comic Sans" in json.dumps(r.json())


def test_second_job_while_running_is_409(client):
    assert post_job(client).status_code == 200
    r = post_job(client)
    assert r.status_code == 409
    assert "already running" in r.json()["detail"]


def test_new_job_allowed_after_previous_done(client):
    jid = post_job(client).json()["job_id"]
    jobs.get(jid).status = "done"
    assert post_job(client).status_code == 200


def test_lyrics_normalised_to_comma_below(client, paths):
    jid = post_job(client, lyrics="Ţine-mă aşa\nŞi ŢARA").json()["job_id"]
    assert (paths / "data" / jid / "lyrics.txt").read_text(encoding="utf-8") == "Ține-mă așa\nȘi ȚARA"


def test_lyrics_file_used_when_no_text(client, paths):
    files = [("song", ("s.mp3", b"ID3")), ("footage", ("c.mp4", b"\x00")),
             ("lyrics_file", ("l.txt", "Ţara mea".encode("utf-8")))]
    r = client.post("/jobs", data={"clip_length": "30"}, files=files)
    assert r.status_code == 200
    assert (paths / "data" / r.json()["job_id"] / "lyrics.txt").read_text(encoding="utf-8") == "Țara mea"


def test_job_view_shape(client):
    jid = post_job(client, caption_style='{"font": "Anton", "highlight": "#39FF14"}').json()["job_id"]
    v = client.get(f"/jobs/{jid}").json()
    assert [s["key"] for s in v["steps"]] == ["trends", "song", "lyrics", "footage", "plan", "render", "judge"]
    assert v["steps"][1]["label"] == "Analysing song"
    assert v["status"] == "analysing"
    assert v["caption_style"]["font"] == "Anton"
    assert v["caption_style"]["highlight"] == "#39FF14"
    assert v["clips"] == []


def test_unknown_job_is_404(client):
    assert client.get("/jobs/nope").status_code == 404


def test_log_appends_plain_lines(client):
    jid = post_job(client).json()["job_id"]
    jobs.log(jobs.get(jid), "Chorus found at 0:47")
    log = client.get(f"/jobs/{jid}").json()["log"]
    assert log[-1]["msg"] == "Chorus found at 0:47"
    assert log[-1]["t"] >= 0


@pytest.fixture
def library(paths):
    lib = paths / "library"
    (lib / "songs").mkdir(parents=True)
    (lib / "lyrics").mkdir()
    (lib / "footage").mkdir()
    (lib / "songs" / "demo.wav").write_bytes(b"RIFF")
    (lib / "lyrics" / "demo.txt").write_text("Ţine-mă", encoding="utf-8")
    (lib / "footage" / "a.mp4").write_bytes(b"\x00")
    (lib / "footage" / "b.mov").write_bytes(b"\x00")
    return lib


def test_library_lists_files(client, library):
    v = client.get("/library").json()
    assert {k: v[k] for k in ("songs", "lyrics", "footage")} == {
        "songs": ["demo.wav"], "lyrics": ["demo.txt"], "footage": ["a.mp4", "b.mov"]}


def test_library_gives_each_footage_files_length(client, library, monkeypatch):
    """The New job form warns under 20 s of footage, so it needs the library clips' lengths."""
    from analysis import media
    monkeypatch.setattr(media, "probe_duration", lambda p: {"a.mp4": 7.5}.get(p.name, 0.0))
    assert client.get("/library").json()["footage_seconds"] == {"a.mp4": 7.5, "b.mov": 0.0}


def test_library_job_uses_library_files(client, library, paths):
    form = {"clip_length": "30", "library_song": "demo.wav", "library_lyrics": "demo.txt",
            "library_footage": ["a.mp4", "b.mov"]}
    r = client.post("/jobs", data=form)
    assert r.status_code == 200
    d = paths / "data" / r.json()["job_id"]
    assert (d / "song.wav").exists()
    assert (d / "lyrics.txt").read_text(encoding="utf-8") == "Ține-mă"
    assert sorted(p.name for p in (d / "footage").iterdir()) == ["a.mp4", "b.mov"]


def test_library_lyrics_text(client, library):
    r = client.get("/library/lyrics/demo.txt")
    assert r.status_code == 200
    assert r.json() == {"name": "demo.txt", "text": "Ține-mă"}


def test_library_lyrics_missing_and_escape(client, library):
    assert client.get("/library/lyrics/nope.txt").status_code == 404
    assert client.get("/library/lyrics/..%2F..%2Fsecret.txt").status_code in (400, 404)


def test_library_rejects_path_escape(client, library):
    r = client.post("/jobs", data={"clip_length": "30", "library_song": "../secret.wav",
                                   "library_lyrics": "demo.txt", "library_footage": ["a.mp4"]})
    assert r.status_code == 400


def test_files_served_from_out(client, paths):
    jid = post_job(client).json()["job_id"]
    (paths / "out" / jid / "proxies").mkdir(parents=True)
    (paths / "out" / jid / "proxies" / "clip.mp4").write_bytes(b"video")
    assert client.get(f"/files/{jid}/proxies/clip.mp4").content == b"video"
    assert client.get(f"/files/{jid}/../../secret").status_code in (400, 404)


def test_download_serves_latest_clip_as_attachment(client, paths):
    jid = post_job(client).json()["job_id"]
    (paths / "out" / jid / "c1").mkdir(parents=True)
    (paths / "out" / jid / "c1" / "clip.mp4").write_bytes(b"final")
    r = client.get(f"/jobs/{jid}/clips/c1/download")
    assert r.content == b"final"
    assert "attachment" in r.headers["content-disposition"]
    assert f"refrencut-{jid}-c1.mp4" in r.headers["content-disposition"]
    assert client.get(f"/jobs/{jid}/clips/c9/download").status_code == 404


def test_start_pipeline_is_the_real_pipeline():
    import pipeline
    assert main.start_pipeline is pipeline.run_job


def test_fonts_served(client):
    assert client.get("/fonts.json").json()["fonts"][0]["family"]
    assert client.get("/fonts/Poppins-ExtraBold.ttf").status_code == 200


def test_library_footage_is_linked_not_copied(client, library, paths):
    # 4.7 GB of library footage must not be copied for every job
    form = {"clip_length": "30", "library_song": "demo.wav", "library_lyrics": "demo.txt", "library_footage": ["a.mp4"]}
    d = paths / "data" / client.post("/jobs", data=form).json()["job_id"]
    assert (d / "footage" / "a.mp4").samefile(library / "footage" / "a.mp4")


def test_demo_points_to_the_finished_demo_job(client, paths):
    from models import CaptionStyle
    job = jobs.create_job(clip_length=30, caption_style=CaptionStyle())
    job.status = "done"
    (paths / "out").mkdir(parents=True, exist_ok=True)
    (paths / "out" / "demo-job.txt").write_text(job.id + "\n", encoding="utf-8")
    assert client.get("/demo").json() == {"job_id": job.id}


def test_visualizer_demo_has_its_own_job(client, paths):
    """The Visualizer demo button opens out/demo-visualizer-job.txt; Load demo keeps out/demo-job.txt."""
    from models import CaptionStyle
    edit, vis = (jobs.create_job(clip_length=30, caption_style=CaptionStyle()) for _ in range(2))
    edit.status = vis.status = "done"
    (paths / "out").mkdir(parents=True, exist_ok=True)
    (paths / "out" / "demo-job.txt").write_text(edit.id, encoding="utf-8")
    (paths / "out" / "demo-visualizer-job.txt").write_text(vis.id, encoding="utf-8")
    assert client.get("/demo?kind=visualizer").json() == {"job_id": vis.id}
    assert client.get("/demo").json() == {"job_id": edit.id}


def test_demo_is_empty_without_a_finished_demo_job(client, paths):
    assert client.get("/demo").json() == {"job_id": None}
    from models import CaptionStyle
    job = jobs.create_job(clip_length=30, caption_style=CaptionStyle())  # still running
    (paths / "out").mkdir(parents=True, exist_ok=True)
    (paths / "out" / "demo-job.txt").write_text(job.id, encoding="utf-8")
    assert client.get("/demo").json() == {"job_id": None}


def test_accepts_a_job_without_footage(client, paths):
    """No footage: the job makes music-visualizer reels (tasks/visualizer.md)."""
    r = post_job(client, footage=())
    assert r.status_code == 200
    assert (paths / "data" / r.json()["job_id"] / "footage").is_dir()


def test_visualizer_styles_and_placement_are_kept_on_the_job(client):
    r = post_job(client, footage=(), data={"visual_styles": "B,D", "symbol_placement": "beside"})
    assert r.status_code == 200
    job = jobs.get(r.json()["job_id"])
    assert job.visual_styles == ["B", "D"] and job.symbol_placement == "beside"


def test_visualizer_defaults_when_not_chosen(client):
    job = jobs.get(post_job(client, footage=()).json()["job_id"])
    assert job.visual_styles == [] and job.symbol_placement is None  # [] = one style per draft (A, B, C, D)


def test_rejects_a_visualizer_style_without_a_reference(client):
    r = post_job(client, footage=(), data={"visual_styles": "A,F"})
    assert r.status_code == 400 and "F" in r.json()["detail"]


def test_rejects_an_unknown_placement(client):
    assert post_job(client, footage=(), data={"symbol_placement": "sideways"}).status_code == 400


# ---------- TikTok benchmark ----------

def test_benchmark_endpoints_round_trip(client, paths, monkeypatch):
    import benchmark
    from test_benchmark import FakeScan

    benchmark.reset()
    monkeypatch.setattr(main, "benchmark_services", FakeScan())
    r = client.post("/benchmark", json={"query": "#muzicaromaneasca"})
    assert r.status_code == 200
    bid = r.json()["id"]
    benchmark.wait(bid, 5)
    got = client.get(f"/benchmark/{bid}").json()
    assert got["status"] == "done" and got["brief"]["n_videos"] == 12
    assert client.get(f"/benchmark/{bid}/files/videos/v0.mp4").status_code == 200
    assert client.get(f"/benchmark/{bid}/files/../../x").status_code in (400, 404)
    assert client.get("/benchmark/0123456789abcdef").status_code == 404
    assert client.post("/benchmark", json={"query": "  "}).status_code == 422
    benchmark.reset()


def test_create_job_takes_a_benchmark_id(client):
    import benchmark
    benchmark.reset()
    benchmark._scans["0123456789abcdef"] = __import__("models").BenchmarkView(
        id="0123456789abcdef", status="scanning", query="#a", country="RO")
    r = post_job(client, data={"benchmark_id": "0123456789abcdef"})
    assert r.status_code == 200
    assert jobs.get(r.json()["job_id"]).benchmark_id == "0123456789abcdef"
    assert post_job(client, data={"benchmark_id": "ffffffffffffffff"}).status_code == 422
    benchmark.reset()
