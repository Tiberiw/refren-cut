import json

import jobs
from fakes import FakeLlm
from judge import judge_clip, sort_clips
from models import CaptionStyle, ClipView

FACTS = {"hook_in_first_2s": True, "cuts": 14, "caption_coverage_pct": 82, "part": "chorus", "length": 30}


def verdict(score, reason="Strong hook, cuts land on the beat."):
    return json.dumps({"score": score, "reason": reason})


def test_judge_returns_score_and_reason(tmp_path):
    mp4 = tmp_path / "clip.mp4"
    mp4.write_bytes(b"\x00")
    llm = FakeLlm([verdict(8.4)])
    assert judge_clip(llm, mp4, FACTS, tmp_path, clip_id="c1", fallback_reason="plan") == (
        8.4, "Strong hook, cuts land on the beat.")
    assert llm.files[0] == [mp4]
    assert '"cuts": 14' in llm.prompts[0]


def test_prompt_states_rubric(tmp_path):
    llm = FakeLlm([verdict(5)])
    judge_clip(llm, tmp_path / "c.mp4", FACTS, tmp_path, clip_id="c1", fallback_reason="plan")
    p = llm.prompts[0].lower()
    assert "first 2 seconds" in p and "beat" in p and "footage" in p
    assert "artist does not need to be visible" in p


def test_score_clamped(tmp_path):
    assert judge_clip(FakeLlm([verdict(14)]), tmp_path / "c.mp4", FACTS, tmp_path,
                      clip_id="c1", fallback_reason="p")[0] == 10.0
    assert judge_clip(FakeLlm([verdict(-2)]), tmp_path / "c.mp4", FACTS, tmp_path,
                      clip_id="c2", fallback_reason="p")[0] == 0.0


def test_failure_keeps_planner_reason(tmp_path):
    assert judge_clip(FakeLlm(["x", "y"]), tmp_path / "c.mp4", FACTS, tmp_path, clip_id="c1",
                      fallback_reason="Opens on the chorus.") == (None, "Opens on the chorus.")


def test_debug_tag_per_clip(tmp_path):
    judge_clip(FakeLlm([verdict(7)]), tmp_path / "c.mp4", FACTS, tmp_path, clip_id="c3", fallback_reason="p")
    assert (tmp_path / "judge-c3.prompt.md").exists()


def make_job(scores: dict, variants: dict | None = None):
    jobs.reset()
    job = jobs.create_job(clip_length=30, caption_style=CaptionStyle())
    for cid, score in scores.items():
        jobs.add_clip(job, ClipView(clip_id=cid, status="ready", part="chorus", length=30, score=score,
                                    variant_of=(variants or {}).get(cid)),
                      after=(variants or {}).get(cid))
    return job


def test_sort_by_score_desc_none_last():
    job = make_job({"c1": 6.0, "c2": None, "c3": 9.1, "c4": 7.5})
    sort_clips(job)
    assert job.order == ["c3", "c4", "c1", "c2"]
    assert job.sorted is True


def test_variants_stay_right_after_their_original():
    job = make_job({"c1": 6.0, "c2": 9.0, "c1-v1": None}, variants={"c1-v1": "c1"})
    sort_clips(job)
    assert job.order == ["c2", "c1", "c1-v1"]


def test_trends_go_into_the_judge_prompt(tmp_path):
    llm = FakeLlm([verdict(7)])
    judge_clip(llm, tmp_path / "c.mp4", FACTS, tmp_path, clip_id="c1", fallback_reason="p",
               trends="- A face in the first 2 s: winners 80%, others 20%")
    assert "- A face in the first 2 s: winners 80%, others 20%" in llm.prompts[0]
