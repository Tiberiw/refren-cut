import json
from collections import Counter

import pytest

from fakes import FakeLlm
from models import ClipPlan, Moment, PlanSet, Shot
from planner import default_plans, plan_clips, validate_plans


@pytest.fixture
def moments() -> list[Moment]:
    return [
        Moment(start=12.0, part="verse", lyric="Pe strada noastră", energy=0.4),
        Moment(start=31.5, part="prechorus_chorus", lyric="Și noaptea vine", energy=0.6),
        Moment(start=47.21, part="chorus", lyric="Ține-mă aproape", energy=0.8),
        Moment(start=49.1, part="hook", lyric="Ține-mă", energy=0.82),
        Moment(start=95.0, part="chorus", lyric="Ține-mă aproape", energy=0.9),
        Moment(start=120.0, part="bridge", lyric="Tonight we dance", energy=0.7),
    ]


@pytest.fixture
def shots() -> list[Shot]:
    return [Shot(id="a-1", footage="a.mp4", start=0, end=3, score=0.9, subject_x=0.4, tags=["artist_face"]),
            Shot(id="a-2", footage="a.mp4", start=3, end=6, score=0.5, tags=["crowd"])]


def plan(start: float, part: str = "chorus", length: float = 30, style: str = "normal") -> dict:
    return {"why": "w", "part": part, "start": start, "length": length, "style": style,
            "prefer_tags": ["artist_face"], "reason": "Strong opening.", "tiktok_caption": "Ține-mă #muzica #fyp #ro"}


def answer(*plans: dict) -> str:
    return json.dumps({"clips": list(plans)})


def as_set(*plans: dict) -> PlanSet:
    return PlanSet(clips=[ClipPlan(**p) for p in plans])


GOOD = answer(plan(47.21), plan(95.0, style="hype"), plan(31.5, "prechorus_chorus", style="calm"),
              plan(120.0, "bridge", length=34))


def test_valid_answer_passes_through(moments, shots, tmp_path):
    ps = plan_clips(FakeLlm([GOOD]), moments=moments, shots=shots, user_length=30, debug_dir=tmp_path)
    assert [c.start for c in ps.clips] == [47.21, 95.0, 31.5, 120.0]
    assert ps.clips[3].length == 34
    assert ps.clips[1].style == "hype"


def test_bad_json_retries_then_uses_default(moments, shots, tmp_path):
    ps = plan_clips(FakeLlm(["nope", "still nope"]), moments=moments, shots=shots, user_length=30,
                    debug_dir=tmp_path)
    assert ps == default_plans(moments, 30)


def test_start_snaps_to_nearest_candidate(moments):
    ps = validate_plans(as_set(plan(47.9), plan(95.0), plan(31.5), plan(120.0)), moments, 30)
    assert ps.clips[0].start == 47.21


def test_part_comes_from_the_candidate(moments):
    ps = validate_plans(as_set(plan(12.0, "chorus"), plan(95.0), plan(31.5), plan(120.0)), moments, 30)
    assert ps.clips[0].part == "verse"


def test_clips_1_to_3_use_user_length_clip_4_clamped(moments):
    ps = validate_plans(as_set(plan(47.21, length=25), plan(95.0, length=25), plan(31.5, length=25),
                               plan(120.0, length=70)), moments, 30)
    assert [c.length for c in ps.clips] == [30, 30, 30, 50]


def test_clip_4_too_short_raised_to_20(moments):
    ps = validate_plans(as_set(plan(47.21), plan(95.0), plan(31.5), plan(120.0, length=8)), moments, 30)
    assert ps.clips[3].length == 20


def test_max_three_per_part(moments):
    ps = validate_plans(as_set(plan(47.21), plan(95.0), plan(47.21), plan(95.0)), moments, 30)
    counts = Counter(c.part for c in ps.clips)
    assert counts["chorus"] <= 3
    assert len(ps.clips) == 4


def test_wrong_number_of_plans_padded_from_default(moments):
    ps = validate_plans(as_set(plan(47.21), plan(95.0)), moments, 30)
    assert len(ps.clips) == 4


def test_too_many_plans_cut_to_four(moments):
    ps = validate_plans(as_set(*[plan(47.21)] * 3, plan(120.0), plan(12.0)), moments, 30)
    assert len(ps.clips) == 4


def test_default_plans_are_valid_and_varied(moments):
    ps = default_plans(moments, 25)
    assert len(ps.clips) == 4
    assert [c.length for c in ps.clips[:3]] == [25, 25, 25]
    assert 20 <= ps.clips[3].length <= 50
    assert len({c.style for c in ps.clips}) >= 2
    assert Counter(c.part for c in ps.clips).most_common(1)[0][1] <= 3
    assert all(c.reason and c.tiktok_caption for c in ps.clips)
    assert all(c.start in {m.start for m in moments} for c in ps.clips)


def test_default_plans_with_a_single_moment():
    ps = default_plans([Moment(start=5.0, part="verse", lyric="la", energy=0.5)], 30)
    assert len(ps.clips) == 4 and all(c.start == 5.0 for c in ps.clips)


def test_prompt_contains_candidates_and_rules(moments, shots, tmp_path):
    llm = FakeLlm([GOOD])
    plan_clips(llm, moments=moments, shots=shots, user_length=30, debug_dir=tmp_path)
    p = llm.prompts[0]
    assert '47.21s | chorus | "Ține-mă aproape" | energy 0.80' in p
    assert "artist_face" in p
    assert "Cuts land on beats" in p          # from docs/editing-rules.md
    assert "$" not in p.replace("$$", "")     # every template variable filled


def test_prompt_and_response_saved(tmp_path, moments, shots):
    plan_clips(FakeLlm([GOOD]), moments=moments, shots=shots, user_length=30, debug_dir=tmp_path)
    assert (tmp_path / "planner.prompt.md").exists()
    assert (tmp_path / "planner.response.json").exists()


def test_trends_go_into_the_prompt(moments, shots, tmp_path):
    llm = FakeLlm(["bad", "bad"])
    plan_clips(llm, moments=moments, shots=shots, user_length=30, debug_dir=tmp_path,
               trends="- Cuts per second: winners 2.0, others 0.8")
    assert "- Cuts per second: winners 2.0, others 0.8" in llm.prompts[0]


def test_default_plans_use_the_benchmark_hashtags(moments):
    plans = default_plans(moments, 30, hashtags=["#popromanesc", "#muzicanoua"])
    assert all(c.tiktok_caption.endswith("#popromanesc #muzicanoua") for c in plans.clips)


def test_the_llm_cannot_mark_a_clip_as_a_trend_version(moments, shots, tmp_path):
    from models import TrendEdit
    raw = json.loads(GOOD)
    raw["clips"][2]["trend"] = {"cut_every_s": 2.0, "length": 24.9}   # what Gemini did on 13 Dec
    trend = TrendEdit(cut_every_s=2.2, length=25)
    ps = plan_clips(FakeLlm([json.dumps(raw)]), moments=moments, shots=shots, user_length=30, debug_dir=tmp_path,
                    trend=trend)
    assert [c.trend is not None for c in ps.clips] == [False, False, False, True, True]
    assert ps.clips[2].length == 30
    ps = plan_clips(FakeLlm([json.dumps(raw)]), moments=moments, shots=shots, user_length=30, debug_dir=tmp_path)
    assert not any(c.trend for c in ps.clips)
