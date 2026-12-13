import json
from dataclasses import replace
from pathlib import Path

import pytest

import config
import jobs
import pipeline
from fakes import FakeLlm
from models import (Adjustment, CaptionStyle, Moment, Project, Section, Shot, SongAnalysis, WordTiming)

FIXTURE = Path(__file__).parent / "fixtures" / "project.json"


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(config, "OUT", tmp_path / "out")
    return tmp_path


@pytest.fixture
def job(paths):
    jobs.reset()
    j = jobs.create_job(clip_length=30, caption_style=CaptionStyle(font="Anton"), job_id="j1")
    d = paths / "data" / "j1"
    (d / "footage").mkdir(parents=True)
    (d / "song.mp3").write_bytes(b"ID3")
    (d / "lyrics.txt").write_text("Ține-mă aproape\nTonight we dance", encoding="utf-8")
    (d / "footage" / "a.mp4").write_bytes(b"\x00")
    (d / "footage" / "IMG_1.MOV").write_bytes(b"\x00")
    return j


SONG = SongAnalysis(bpm=120, duration=180, beats=[i * 0.5 for i in range(360)],
                    beat_positions=[i % 4 + 1 for i in range(360)], downbeats=[i * 2.0 for i in range(90)],
                    sections=[Section(start=40, end=60, label="chorus"), Section(start=90, end=110, label="chorus")],
                    peaks=[0.5] * 800)
MOMENTS = [Moment(start=40, part="chorus", lyric="Ține-mă aproape", energy=0.8),
           Moment(start=30, part="verse", lyric="Tonight we dance", energy=0.4),
           Moment(start=90, part="chorus", lyric="Ține-mă aproape", energy=0.9),
           Moment(start=120, part="bridge", lyric="La la", energy=0.6)]
PLANS = json.dumps({"clips": [
    {"why": "w", "part": "chorus", "start": 90, "length": 30, "style": "hype", "prefer_tags": [],
     "reason": f"Plan reason {i}", "tiktok_caption": "Ține-mă #fyp #muzica #ro"}
    for i in range(3)] + [
    {"why": "w", "part": "bridge", "start": 120, "length": 42, "style": "calm", "prefer_tags": [],
     "reason": "Plan reason 3", "tiktok_caption": "La la #fyp #muzica #ro"}]})


def verdict(score):
    return json.dumps({"score": score, "reason": f"Judge says {score}"})


class Calls:
    def __init__(self):
        self.built: list[dict] = []
        self.rendered: list[str] = []


def fake_services(calls: Calls, *, llm_answers=None, render_fails=(), align_fails=False, song_fails=False,
                  make_symbol=None, footage_seconds=60.0):
    def build_project(**kw) -> Project:
        calls.built.append(kw)
        p = Project.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
        from models import Visual
        frame = {} if kw["shots"] else {"width": 1920, "height": 1080}
        return p.model_copy(update={**frame, "visual": None if kw["shots"] else Visual(style="A"),
                                    "job_id": kw["job_id"], "clip_id": kw["clip_id"], "length": kw["plan"].length,
                                    "part": kw["plan"].part, "pack": kw["pack"], "look": kw["look"],
                                    "caption_style": kw["caption_style"],
                                    "meta": p.meta.model_copy(update={"reason": kw["plan"].reason,
                                                                      "ai_pick": kw["ai_pick"]})})

    def render_clip(project: Project, out_path: Path) -> Path:
        if project.clip_id in render_fails:
            raise RuntimeError("render service down")
        calls.rendered.append(project.clip_id)
        out_path.write_bytes(b"mp4")
        return out_path

    def analyse_song(wav, debug_dir):
        if song_fails:
            raise RuntimeError("replicate down")
        return SONG

    def align_words(audio, text):
        if align_fails:
            from analysis.voice import VoiceError
            raise VoiceError("Lyric timing failed: 500")
        return [WordTiming(w="Ține-mă", start=40.2, end=40.6, line=0)]

    def touch(src, dst, *a):
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Path(dst).write_bytes(b"x")
        return Path(dst)

    return pipeline.Services(
        llm=FakeLlm(llm_answers if llm_answers is not None else [PLANS] + [verdict(s) for s in (6.0, 9.0, 7.0, 8.0)]),
        prepare_song=touch,
        make_proxy=touch,
        thumbnail=lambda src, t, dst: touch(src, dst),
        probe_duration=lambda p: footage_seconds,
        analyse_song=analyse_song,
        analyse_song_fallback=lambda wav: SONG.model_copy(update={"sections": []}),
        waveform_peaks=lambda wav: [0.1, 0.9, 0.4],
        song_energy=lambda wav: [0.5] * 180,
        isolate_vocals=lambda wav, dst: wav,
        align_words=align_words,
        vocal_peaks=lambda p: [41.0],
        analyse_footage=lambda llm, files, debug_dir, workers=1: [
            Shot(id=f"{f.stem}-1", footage=f.name, start=0, end=3, score=0.8, tags=["crowd"]) for f in files],
        ensure_chorus=lambda song, words, lines: song,
        find_moments=lambda song, words, energy: MOMENTS,
        assign_pack=lambda i: (["punch", "flash", "cinematic", "minimal"][i % 4],
                               ["punchy", "cold", "film", "warm"][i % 4]),
        looks=lambda: {"warm": Adjustment(temperature=0.2)},
        build_project=build_project,
        render_clip=render_clip,
        make_symbol=make_symbol,
    )


def run(job, **kw):
    calls = Calls()
    pipeline.run_job_sync(job, fake_services(calls, **kw))
    return calls


def test_fake_run_makes_4_ready_clips(job):
    run(job)
    v = jobs.view(job)
    assert v.status == "done"
    assert len(v.clips) == 4 and all(c.status == "ready" for c in v.clips)
    assert all(c.video_url and c.video_url.endswith(f"/files/j1/{c.clip_id}/clip.mp4?v=0") for c in v.clips)


def test_clip_4_is_ai_pick(job):
    calls = run(job)
    assert [kw["ai_pick"] for kw in calls.built] == [False, False, False, True]
    c4 = job.clips["c4"]
    assert c4.ai_pick and c4.length == 42


def test_each_clip_gets_its_own_pack_and_look(job):
    calls = run(job)
    assert len({(kw["pack"], kw["look"]) for kw in calls.built}) == 4
    assert all(kw["caption_style"].font == "Anton" for kw in calls.built)


def test_judged_and_sorted_after_all(job):
    run(job)
    v = jobs.view(job)
    assert v.sorted is True
    assert [c.score for c in v.clips] == [9.0, 8.0, 7.0, 6.0]
    assert v.clips[0].reason == "Judge says 9.0"


def test_judge_failure_keeps_planner_reason(job):
    run(job, llm_answers=[PLANS] + ["bad"] * 8)
    v = jobs.view(job)
    assert v.status == "done" and all(c.score is None for c in v.clips)
    assert v.clips[0].reason.startswith("Plan reason")


def test_song_analysis_failure_uses_fallback(job):
    run(job, song_fails=True)
    assert jobs.view(job).status == "done"
    assert any("fallback" in line.msg.lower() for line in job.log)


def test_alignment_failure_continues_without_captions(job):
    calls = run(job, align_fails=True)
    assert jobs.view(job).status == "done"
    assert all(kw["words"] == [] for kw in calls.built)
    assert any("Lyric timing failed" in line.msg for line in job.log)


def test_render_failure_marks_only_that_clip_failed(job):
    run(job, render_fails={"c2"})
    v = jobs.view(job)
    assert v.status == "done"
    assert {c.clip_id: c.status for c in v.clips}["c2"] == "failed"
    assert sum(c.status == "ready" for c in v.clips) == 3


def test_all_renders_failing_fails_the_job(job):
    run(job, render_fails={"c1", "c2", "c3", "c4"})
    v = jobs.view(job)
    assert v.status == "failed" and v.error


def test_steps_all_done_and_log_per_step(job):
    run(job)
    assert all(s.state == "done" for s in job.steps if s.key != "trends")   # no benchmark: skipped
    text = " ".join(line.msg for line in job.log)
    for phrase in ("Tempo 120 BPM", "Chorus", "shots", "Plan", "Rendered", "Scored"):
        assert phrase in text


def test_project_files_written(job, paths):
    run(job)
    d = paths / "out" / "j1" / "c1"
    assert (d / "project.v0.json").read_text(encoding="utf-8") == (d / "project.json").read_text(encoding="utf-8")
    assert (d / "clip.mp4").exists()


def test_analysis_cached_for_editor(job, paths):
    run(job)
    a = paths / "out" / "j1" / "analysis"
    for name in ("song", "words", "shots", "moments", "vocal_peaks", "footage_durations"):
        assert (a / f"{name}.json").exists()


def test_job_view_has_song_shots_moments_looks(job):
    run(job)
    v = jobs.view(job)
    assert v.song and v.song.peaks == [0.1, 0.9, 0.4] and v.song.sections
    assert {s.footage for s in v.shots} == {"a.mp4", "IMG_1.mp4"}
    assert v.shots[0].thumb_url.endswith(f"/files/j1/thumbs/{v.shots[0].id}.jpg")
    assert len(v.moments) == 4
    assert "warm" in v.looks


def test_proxies_named_mp4(job, paths):
    run(job)
    assert sorted(p.name for p in (paths / "out" / "j1" / "proxies").iterdir()) == ["IMG_1.mp4", "a.mp4"]


def test_allin1_and_lyric_timing_both_failing_still_makes_4_clips(job):
    """Review Focus 2 with the real markers code: no sections, no word timings → energy fallback moments."""
    from analysis import markers
    calls = Calls()
    s = replace(fake_services(calls, song_fails=True, align_fails=True),
                ensure_chorus=markers.ensure_chorus, find_moments=markers.find_moments)
    pipeline.run_job_sync(job, s)
    v = jobs.view(job)
    assert v.status == "done", v.error
    assert len(v.clips) == 4 and all(c.status == "ready" for c in v.clips)
    assert v.moments and all(m.start in SONG.downbeats for m in v.moments)


# ---------- footage prep: parallel + cached ----------

def _slow_proxy(calls: list, active: list, peak: list):
    import threading
    import time
    lock = threading.Lock()

    def make_proxy(src, dst):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.15)
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Path(dst).write_bytes(b"proxy of " + Path(src).read_bytes())
        calls.append(Path(src).name)
        with lock:
            active[0] -= 1
        return Path(dst)
    return make_proxy


def _job_with_footage(paths, job_id, files: dict[str, bytes]):
    j = jobs.create_job(clip_length=30, caption_style=CaptionStyle(), job_id=job_id)
    d = paths / "data" / job_id
    (d / "footage").mkdir(parents=True)
    (d / "song.mp3").write_bytes(b"ID3")
    (d / "lyrics.txt").write_text("Ține-mă aproape\nTonight we dance", encoding="utf-8")
    for name, body in files.items():
        (d / "footage" / name).write_bytes(body)
    return j


FOUR = {f"f{i}.mp4": f"clip {i}".encode() * 1000 for i in range(4)}


def test_proxies_made_in_parallel(paths):
    jobs.reset()
    calls, active, peak = [], [0], [0]
    j = _job_with_footage(paths, "p1", FOUR)
    s = replace(fake_services(Calls()), make_proxy=_slow_proxy(calls, active, peak))
    pipeline.run_job_sync(j, s)
    assert j.status == "done", j.error
    assert sorted(calls) == sorted(FOUR) and peak[0] > 1
    assert sorted(p.name for p in (paths / "out" / "p1" / "proxies").iterdir()) == sorted(FOUR)


def test_proxy_cache_reused_by_the_next_job(paths):
    jobs.reset()
    calls, active, peak = [], [0], [0]
    mk = _slow_proxy(calls, active, peak)
    for jid in ("a", "b"):
        j = _job_with_footage(paths, jid, FOUR)
        pipeline.run_job_sync(j, replace(fake_services(Calls()), make_proxy=mk))
        assert j.status == "done", j.error
    assert len(calls) == 4  # the second job made none
    p = paths / "out" / "b" / "proxies" / "f0.mp4"
    assert p.read_bytes() == b"proxy of " + FOUR["f0.mp4"]
    assert any("cache" in line.msg.lower() for line in jobs.get("b").log)


def test_proxy_cache_misses_when_the_footage_changes(paths):
    jobs.reset()
    calls, active, peak = [], [0], [0]
    mk = _slow_proxy(calls, active, peak)
    pipeline.run_job_sync(_job_with_footage(paths, "a", {"same.mp4": b"old take" * 500}),
                          replace(fake_services(Calls()), make_proxy=mk))
    pipeline.run_job_sync(_job_with_footage(paths, "b", {"same.mp4": b"new take" * 500}),
                          replace(fake_services(Calls()), make_proxy=mk))
    assert calls == ["same.mp4", "same.mp4"]
    assert (paths / "out" / "b" / "proxies" / "same.mp4").read_bytes() == b"proxy of " + b"new take" * 500


def test_identical_footage_files_make_one_proxy(paths):
    jobs.reset()
    calls, active, peak = [], [0], [0]
    j = _job_with_footage(paths, "dup", {"a.mp4": b"same" * 900, "copy of a.mp4": b"same" * 900})
    pipeline.run_job_sync(j, replace(fake_services(Calls()), make_proxy=_slow_proxy(calls, active, peak)))
    assert j.status == "done", j.error
    assert len(calls) == 1
    assert sorted(p.name for p in (paths / "out" / "dup" / "proxies").iterdir()) == ["a.mp4", "copy of a.mp4"]


# ---------- analysis cache across jobs ----------

class Counter:
    def __init__(self):
        self.n: dict[str, int] = {}

    def hit(self, k):
        self.n[k] = self.n.get(k, 0) + 1


def counted_services(c: Counter, *, song_fails=False, align_fails=False, motion_for=()):
    base = fake_services(Calls(), song_fails=song_fails, align_fails=align_fails)

    def analyse_song(wav, debug_dir):
        c.hit("allin1")
        return base.analyse_song(wav, debug_dir)

    def isolate_vocals(wav, dst):
        c.hit("isolate")
        Path(dst).write_bytes(b"vocals")
        return Path(dst)

    def align_words(audio, text):
        c.hit("align")
        return base.align_words(audio, text)

    def analyse_footage_file(llm, f, debug_dir, upload=None):
        c.hit(f"footage:{f.name}")
        c.uploads = getattr(c, "uploads", []) + [(f.name, upload)]
        source = "motion" if f.name in motion_for else "gemini"
        return [Shot(id="", footage=f.name, start=0, end=3, score=0.8, tags=["crowd"])], source

    return replace(base, analyse_song=analyse_song, isolate_vocals=isolate_vocals, align_words=align_words,
                   analyse_footage_file=analyse_footage_file)


def two_jobs(paths, c, files=None, lyrics=("Ține-mă aproape\nTonight we dance",) * 2, ids=("a", "b"), **kw):
    out = []
    for jid, text in zip(ids, lyrics):
        jobs.reset()
        j = _job_with_footage(paths, jid, files or {"x.mp4": b"x" * 3000, "y.mp4": b"y" * 3000})
        (paths / "data" / jid / "lyrics.txt").write_text(text, encoding="utf-8")
        pipeline.run_job_sync(j, counted_services(c, **kw))
        assert j.status == "done", j.error
        out.append(j)
    return out


def test_song_analysis_cached_across_jobs(paths):
    c = Counter()
    a, b = two_jobs(paths, c)
    assert c.n["allin1"] == 1
    assert b.song and b.song.beats == a.song.beats
    assert any("cache" in line.msg.lower() for line in b.log)


def test_song_fallback_is_not_cached_so_allin1_is_retried(paths):
    c = Counter()
    two_jobs(paths, c, song_fails=True)
    assert c.n["allin1"] == 2


def test_lyric_timing_cached_per_song_and_lyrics(paths):
    c = Counter()
    two_jobs(paths, c)
    assert c.n["isolate"] == 1 and c.n["align"] == 1
    c2 = Counter()
    two_jobs(paths, c2, lyrics=("Ține-mă aproape\nTonight we dance", "Alte versuri"), ids=("c", "d"))
    assert c2.n.get("isolate", 0) == 0  # vocals of this song are cached from the first pair
    assert c2.n["align"] == 1  # the first lyrics were cached; new lyrics need a new alignment


def test_failed_alignment_is_not_cached(paths):
    c = Counter()
    two_jobs(paths, c, align_fails=True)
    assert c.n["align"] == 2


def test_footage_analysis_cached_per_file_only_when_gemini_answered(paths):
    c = Counter()
    a, b = two_jobs(paths, c, motion_for=("y.mp4",))
    assert c.n["footage:x.mp4"] == 1  # Gemini answer reused
    assert c.n["footage:y.mp4"] == 2  # motion-scan fallback: ask Gemini again next time
    assert [s.id for s in b.shots] == [s.id for s in a.shots] == ["x-1", "y-1"]


def test_gemini_gets_a_small_copy_and_the_proxy_if_the_copy_fails(paths):
    c = Counter()
    made = []

    def small(src, dst):
        if src.name == "y.mp4":
            raise RuntimeError("ffmpeg broke")
        made.append(src.name)
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Path(dst).write_bytes(b"small")
        return Path(dst)

    jobs.reset()
    j = _job_with_footage(paths, "s1", {"x.mp4": b"x" * 3000, "y.mp4": b"y" * 3000})
    pipeline.run_job_sync(j, replace(counted_services(c), make_analysis_copy=small))
    assert j.status == "done", j.error
    up = dict(c.uploads)
    assert up["x.mp4"].name == "x.mp4" and up["x.mp4"].parent.name == "analysis_copies"
    assert up["y.mp4"] is None  # Gemini watches the proxy itself
    # a second job finds both answers cached: no copies made, nothing uploaded
    made.clear()
    jobs.reset()
    j2 = _job_with_footage(paths, "s2", {"x.mp4": b"x" * 3000, "y.mp4": b"y" * 3000})
    pipeline.run_job_sync(j2, replace(counted_services(c), make_analysis_copy=small))
    assert made == []


def test_gemini_requests_are_batched_10_files_at_a_time(paths):
    jobs.reset()
    batches = []

    def batch(llm, items, debug_dir):
        batches.append([f.name for f, _ in items])
        return [([Shot(id="", footage=f.name, start=0, end=3, score=0.7, tags=["crowd"])], "gemini") for f, _ in items]

    files = {f"f{i:02d}.mp4": f"clip {i}".encode() * 500 for i in range(23)}
    j = _job_with_footage(paths, "batch", files)
    pipeline.run_job_sync(j, replace(fake_services(Calls()), analyse_footage_file=lambda *a, **k: ([], "motion"),
                                     analyse_footage_batch=batch, make_analysis_copy=None))
    assert j.status == "done", j.error
    assert sorted(len(b) for b in batches) == [3, 10, 10]
    assert len(j.shots) == 23
    # all cached now: a second job makes no request at all
    batches.clear()
    jobs.reset()
    j2 = _job_with_footage(paths, "batch2", files)
    pipeline.run_job_sync(j2, replace(fake_services(Calls()), analyse_footage_file=lambda *a, **k: ([], "motion"),
                                      analyse_footage_batch=batch, make_analysis_copy=None))
    assert batches == []


def test_judge_watches_a_small_copy_of_each_clip(job):
    calls = Calls()
    made = []

    def judge_copy(src, dst):
        made.append(Path(src).parent.name)
        Path(dst).write_bytes(b"small")
        return Path(dst)

    s = replace(fake_services(calls), make_judge_copy=judge_copy)
    pipeline.run_job_sync(job, s)
    assert job.status == "done", job.error
    judged = [fs[0] for fs in s.llm.files if fs and fs[0].name.startswith("judge")]
    assert sorted(made) == ["c1", "c2", "c3", "c4"] and len(judged) == 4


# ---------- speed: don't wait for proxies, judge while the next clip renders ----------

def _batch_recorder(order: list, seen: list):
    def batch(llm, items, debug_dir):
        order.append("analysis")
        seen.extend(f.name for f, _ in items)
        return [([Shot(id="", footage=f.name, start=0, end=3, score=0.7, tags=["crowd"])], "gemini") for f, _ in items]
    return batch


def test_gemini_watches_the_footage_before_the_proxies_are_made(paths):
    import threading
    jobs.reset()
    order, seen = [], []
    analysed = threading.Event()
    batch = _batch_recorder(order, seen)

    def batch_and_signal(*a):
        out = batch(*a)
        analysed.set()
        return out

    def make_proxy(src, dst):
        analysed.wait(3)
        order.append("proxy")
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Path(dst).write_bytes(b"p")
        return Path(dst)

    j = _job_with_footage(paths, "early", {"IMG_1.MOV": b"phone" * 900, "a.mp4": b"cam" * 900})
    pipeline.run_job_sync(j, replace(fake_services(Calls()), make_proxy=make_proxy, make_analysis_copy=None,
                                     analyse_footage_file=lambda *a, **k: ([], "motion"),
                                     analyse_footage_batch=batch_and_signal))
    assert j.status == "done", j.error
    assert order[0] == "analysis"
    assert sorted(seen) == ["IMG_1.MOV", "a.mp4"]            # Gemini got the originals' small copies, not proxies
    assert {s.footage for s in j.shots} == {"IMG_1.mp4", "a.mp4"}  # shots still name the proxies
    assert sorted(p.name for p in (paths / "out" / "early" / "proxies").iterdir()) == ["IMG_1.mp4", "a.mp4"]


def test_a_clip_renders_as_soon_as_its_own_proxies_exist(paths):
    import threading
    jobs.reset()
    rendered = threading.Event()
    late_made_after_render = []

    def make_proxy(src, dst):
        if Path(src).name == "late.mp4":
            late_made_after_render.append(rendered.wait(3))
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Path(dst).write_bytes(b"p")
        return Path(dst)

    calls = Calls()
    base = fake_services(calls)

    def build_project(**kw):
        p = base.build_project(**kw)
        shot = p.shots[0].model_copy(update={"footage": "proxies/early.mp4"})
        return p.model_copy(update={"shots": [shot]})

    def render_clip(project, out_path):
        assert (paths / "out" / "fast" / "proxies" / "early.mp4").is_file()
        rendered.set()
        return base.render_clip(project, out_path)

    j = _job_with_footage(paths, "fast", {"early.mp4": b"e" * 900, "late.mp4": b"l" * 900})
    pipeline.run_job_sync(j, replace(base, make_proxy=make_proxy, build_project=build_project,
                                     render_clip=render_clip, make_analysis_copy=None,
                                     analyse_footage_file=lambda *a, **k: ([], "motion"),
                                     analyse_footage_batch=_batch_recorder([], [])))
    assert j.status == "done", j.error
    assert late_made_after_render == [True]  # late.mp4's proxy didn't hold up the first render
    assert (paths / "out" / "fast" / "proxies" / "late.mp4").is_file()  # but every proxy exists when the job is done


def test_the_judge_works_while_the_next_clip_renders(job):
    import threading
    calls = Calls()
    base = fake_services(calls)
    c2_rendering = threading.Event()
    overlapped = []

    class SlowJudge(type(base.llm)):
        def _raw(self, prompt, schema, files):
            if files and Path(files[0]).parent.name == "c1":
                overlapped.append(c2_rendering.wait(3))
            return super()._raw(prompt, schema, files)

    llm = SlowJudge(base.llm.answers)

    def render_clip(project, out_path):
        if project.clip_id == "c2":
            c2_rendering.set()
        return base.render_clip(project, out_path)

    pipeline.run_job_sync(job, replace(base, llm=llm, render_clip=render_clip))
    v = jobs.view(job)
    assert v.status == "done", v.error
    assert overlapped == [True]
    assert sorted(c.score for c in v.clips) == [6.0, 7.0, 8.0, 9.0]  # every clip still judged, sorted at the end
    assert [c.score for c in v.clips] == [9.0, 8.0, 7.0, 6.0]


def test_editing_either_footage_prompt_invalidates_cached_shots(tmp_path, monkeypatch):
    for name in ("footage", "footage_batch"):
        (tmp_path / f"{name}.md").write_text("v1", encoding="utf-8")
    monkeypatch.setattr(pipeline, "PROMPTS_DIR", tmp_path)
    before = pipeline.shots_salt()
    (tmp_path / "footage_batch.md").write_text("v2: prefer close-ups", encoding="utf-8")
    after_batch = pipeline.shots_salt()
    (tmp_path / "footage.md").write_text("v2", encoding="utf-8")
    assert len({before, after_batch, pipeline.shots_salt()}) == 3


def test_no_footage_makes_4_visualizer_clips(job, paths):
    for f in (paths / "data" / "j1" / "footage").iterdir():
        f.unlink()
    calls = run(job)
    v = jobs.view(job)
    assert v.status == "done" and len(v.clips) == 4 and all(c.status == "ready" for c in v.clips)
    assert all(b["shots"] == [] for b in calls.built)
    assert any("visualizer" in line.msg for line in v.log)


def _no_footage(paths):
    for f in (paths / "data" / "j1" / "footage").iterdir():
        f.unlink()


def test_no_footage_attaches_the_lyric_symbol_to_every_draft(job, paths):
    _no_footage(paths)
    seen = []

    def make_symbol(llm, lyrics, out_dir, debug_dir):
        seen.append(lyrics)
        (out_dir / "symbol.png").write_bytes(b"png")
        return {"symbol": "a dried rose crumbling into ash", "mapping": "The flowers he never brought."}

    calls = Calls()
    pipeline.run_job_sync(job, fake_services(calls, make_symbol=make_symbol))
    assert len(seen) == 1 and "Ține-mă aproape" in seen[0]
    for cid in ("c1", "c2", "c3", "c4"):
        p = Project.model_validate_json((paths / "out" / "j1" / cid / "project.json").read_text(encoding="utf-8"))
        assert p.visual is not None and p.visual.symbol == "symbol.png"
    assert any("Chosen symbol: a dried rose crumbling into ash" in l.msg for l in jobs.view(job).log)


def test_each_image_draft_gets_a_different_object(job, paths):
    """User, 13 Dec: the colour, black & white and second colour drafts each show their own generated object."""
    _no_footage(paths)

    def make_symbol(llm, lyrics, out_dir, debug_dir):
        for f in ("symbol.png", "symbol-2.png", "symbol-3.png", "artwork.png"):
            (out_dir / f).write_bytes(b"png")
        return {"symbol": "a phone case", "mapping": "m", "accent": "#FF0000", "artwork": "artwork.png",
                "symbols": [{"file": "symbol.png", "symbol": "a phone case", "accent": "#FF0000"},
                            {"file": "symbol-2.png", "symbol": "a sweatshirt", "accent": "#00FF00"},
                            {"file": "symbol-3.png", "symbol": "a photograph", "accent": "#0000FF"}]}

    from project import VARIANTS
    base = fake_services(Calls(), make_symbol=make_symbol)

    def build_project(**kw):  # the real draft tree: colour, mono, cd, colour
        p = base.build_project(**kw)
        p.visual.object = VARIANTS[(kw["seed"] - 1) % len(VARIANTS)][0]
        return p

    pipeline.run_job_sync(job, replace(base, build_project=build_project))
    vis = [Project.model_validate_json((paths / "out" / "j1" / c / "project.json").read_text(encoding="utf-8")).visual
           for c in ("c1", "c2", "c3", "c4")]
    images = [v for v in vis if v.object != "cd"]
    assert sorted(v.symbol for v in images) == ["symbol-2.png", "symbol-3.png", "symbol.png"]
    assert len({v.accent for v in images}) == 3  # each image's own accent colour
    assert all(v.artwork == "artwork.png" for v in vis if v.object == "cd")
    assert any("a phone case; a sweatshirt; a photograph" in l.msg for l in jobs.view(job).log)


def test_footage_jobs_make_no_symbol(job):
    seen = []
    pipeline.run_job_sync(job, fake_services(Calls(), make_symbol=lambda *a: seen.append(a)))
    assert seen == []


def test_a_failed_symbol_still_makes_the_visualizer(job, paths):
    _no_footage(paths)
    pipeline.run_job_sync(job, fake_services(Calls(), make_symbol=lambda *a: None))
    v = jobs.view(job)
    assert v.status == "done" and all(c.status == "ready" for c in v.clips)
    p = Project.model_validate_json((paths / "out" / "j1" / "c1" / "project.json").read_text(encoding="utf-8"))
    assert p.visual is not None and p.visual.symbol is None


def test_the_job_visualizer_picks_reach_every_draft(job, paths):
    _no_footage(paths)
    job.visual_styles, job.symbol_placement = ["C"], "behind"
    calls = run(job)
    assert all(b["visual_styles"] == ["C"] and b["symbol_placement"] == "behind" for b in calls.built)


# ---------- TikTok benchmark ----------

import threading as _threading

import benchmark as bench
from models import BenchmarkView, TrendBrief, TrendRule

BRIEF = TrendBrief(query="#muzicaromaneasca", country="RO", scanned_at="2026-12-12T20:00:00+00:00", n_videos=48,
                   n_watched=45, rules=[TrendRule(text="Open on the chorus, hook or drop", winners="90%", others="40%")],
                   hashtags=["#muzicaromaneasca", "#popromanesc"])


def _with_brief(job, paths, brief=BRIEF, status="done"):
    bench.reset()
    sid = "0123456789abcdef"
    if status == "done":
        d = bench.folder(sid)
        d.mkdir(parents=True)
        (d / "brief.json").write_text(brief.model_dump_json(), encoding="utf-8")
    else:
        bench._scans[sid] = BenchmarkView(id=sid, status=status, message="APIFY_TOKEN is missing in .env",
                                          query="#a", country="RO")
        ev = _threading.Event()
        if status == "failed":
            ev.set()
        bench._done[sid] = ev
    job.benchmark_id = sid
    return sid


def _run_with_llm(job):
    calls = Calls()
    s = fake_services(calls)
    pipeline.run_job_sync(job, s)
    return s.llm


def _step(job, key):
    return next(st.state for st in job.steps if st.key == key)


def test_without_a_benchmark_the_trends_step_is_skipped(job):
    llm = _run_with_llm(job)
    assert _step(job, "trends") == "skipped"
    assert "No TikTok benchmark for this job." in llm.prompts[0]          # planner
    assert "No TikTok benchmark for this job." in llm.prompts[-1]         # a judge
    assert jobs.view(job).benchmark is None


def test_a_done_benchmark_reaches_planner_judge_and_view(job, paths):
    _with_brief(job, paths)
    llm = _run_with_llm(job)
    assert _step(job, "trends") == "done"
    assert "Open on the chorus, hook or drop: winners 90%, others 40%" in llm.prompts[0]
    assert "Open on the chorus, hook or drop: winners 90%, others 40%" in llm.prompts[-1]
    assert any("Benchmarked against 48 TikToks" in line.msg for line in job.log)
    assert jobs.view(job).benchmark.brief.n_videos == 48
    assert job.status == "done"


def test_a_scan_still_running_past_the_grace_is_skipped(job, paths, monkeypatch):
    monkeypatch.setattr(bench, "PLAN_GRACE_S", 0.1)
    _with_brief(job, paths, status="scanning")
    llm = _run_with_llm(job)
    assert _step(job, "trends") == "skipped"
    assert any("TikTok benchmark not ready; planning without it" in line.msg for line in job.log)
    assert "No TikTok benchmark for this job." in llm.prompts[0]
    assert sum(c.status == "ready" for c in job.clips.values()) == 4


def test_a_failed_scan_is_logged_and_the_job_goes_on(job, paths):
    _with_brief(job, paths, status="failed")
    _run_with_llm(job)
    assert _step(job, "trends") == "skipped"
    assert any("TikTok benchmark skipped: APIFY_TOKEN is missing in .env" in line.msg for line in job.log)
    assert job.status == "done"


def _trend_run(job, paths):
    from models import Measures

    _with_brief(job, paths, brief=BRIEF.model_copy(update={"profile": {"cuts_per_s": 0.5, "on_beat": 0.3,
                                                                         "hook_s": 1.5, "duration": 25.0}}))
    calls = Calls()
    s = fake_services(calls, llm_answers=[PLANS] + [verdict(x) for x in (6.0, 9.0, 7.0, 8.0, 7.5)])
    s.measure = lambda mp4: Measures(duration=25.0, cuts=12, cuts_per_s=0.48, on_beat=1.0, hook_s=0.5)
    pipeline.run_job_sync(job, s)
    return calls, s


def test_a_benchmark_adds_a_second_trend_version_5_clips(job, paths):
    calls, _ = _trend_run(job, paths)
    assert sorted(job.clips) == ["c1", "c2", "c3", "c4", "c5"]
    assert [bool(b["plan"].trend) for b in calls.built] == [False, False, False, True, True]
    assert all(b["plan"].trend.cut_every_s == 2.0 and b["plan"].length == 25 for b in calls.built[3:])
    assert [job.clips[c].trend for c in ("c1", "c2", "c3", "c4", "c5")] == [False, False, False, True, True]
    assert calls.built[4]["plan"].start != calls.built[3]["plan"].start   # a different moment


def test_the_score_is_the_judges_and_trend_clips_get_a_fit_tag(job, paths):
    _, s = _trend_run(job, paths)
    assert [job.clips[c].score for c in ("c1", "c2", "c3", "c4", "c5")] == [6.0, 9.0, 7.0, 8.0, 7.5]
    assert job.clips["c4"].trend_fit == "3/4"      # the fake plan opens clip 4 on the bridge
    assert any("bridge" in n for n in job.clips["c4"].trend_notes)
    assert job.clips["c1"].trend_fit is None
    assert all('"trend' not in p for p in s.llm.prompts[1:])       # the judge isn't shown a trend score


def test_without_a_benchmark_still_4_clips_and_no_trend(job):
    calls = run(job)
    assert sorted(job.clips) == ["c1", "c2", "c3", "c4"]
    assert not any(b["plan"].trend for b in calls.built)


def test_under_20s_of_footage_makes_the_generated_visualizer_without_watching_it(job, paths):
    watched, made = [], []

    def make_symbol(llm, lyrics, out_dir, debug_dir):
        made.append(1)
        return None

    calls = Calls()
    services = fake_services(calls, make_symbol=make_symbol, footage_seconds=6.0)  # 2 files × 6 s = 12 s
    orig = services.analyse_footage
    services.analyse_footage = lambda *a, **kw: watched.append(1) or orig(*a, **kw)
    pipeline.run_job_sync(job, services)
    v = jobs.view(job)
    assert v.status == "done" and all(c.status == "ready" for c in v.clips)
    assert watched == [] and made == [1]
    assert all(b["shots"] == [] for b in calls.built)
    assert any("Less than 20 s of footage" in l.msg for l in v.log)


def test_clip_cards_know_the_video_size(job, paths):
    pipeline.run_job_sync(job, fake_services(Calls(), footage_seconds=6.0))  # 12 s: the 16:9 visualizer
    assert all((c.width, c.height) == (1920, 1080) for c in jobs.view(job).clips)


# ---------- trend versions need a normal edit; the judge knows the reel kind ----------

@pytest.mark.parametrize("seconds", [6.0, 15.0])     # 12 s: the 16:9 visualizer; 30 s: the slow collage
def test_too_little_footage_for_a_normal_edit_means_no_trend_versions(job, paths, seconds):
    _with_brief(job, paths, brief=BRIEF.model_copy(update={"profile": {"cuts_per_s": 0.5, "duration": 25.0}}))
    calls = Calls()
    pipeline.run_job_sync(job, fake_services(calls, footage_seconds=seconds))
    assert sorted(job.clips) == ["c1", "c2", "c3", "c4"]
    assert not any(b["plan"].trend for b in calls.built)
    assert any("no TikTok trend versions" in line.msg for line in job.log)
    assert jobs.view(job).benchmark is not None          # the trends panel still shows


def test_the_judge_is_told_the_reel_kind(job, paths):
    calls = Calls()
    s = fake_services(calls, footage_seconds=6.0)
    pipeline.run_job_sync(job, s)
    judge_prompt = s.llm.prompts[-1]
    assert '"reel_kind": "visualizer"' in judge_prompt and '"format": "16:9"' in judge_prompt
    assert "no cuts and no footage are by design" in judge_prompt
