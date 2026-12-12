from config import LIMITS
from packs import LOOKS, PACKS, assign


def test_four_packs_differ():
    assert len({(p.punch, tuple(p.transitions), tuple(p.beat_effects), p.build_zoom) for p in PACKS.values()}) == 4


def test_assign_gives_each_clip_its_own_pack_and_look():
    pairs = [assign(i) for i in range(4)]
    assert pairs == [("punch", "punchy"), ("flash", "cold"), ("cinematic", "film"), ("minimal", "warm")]
    assert assign(4) == assign(0) and assign(5) == assign(1)


def test_looks_differ_and_stay_in_limits():
    assert set(LOOKS) == {"warm", "cold", "punchy", "film"}
    assert len({tuple(l.model_dump().values()) for l in LOOKS.values()}) == 4
    for look in LOOKS.values():
        for k, v in look.model_dump().items():
            lo, hi = LIMITS["adjustment"][k]
            assert lo <= v <= hi


def test_pack_punch_in_limits():
    lo, hi = LIMITS["punch"]
    assert all(lo <= p.punch <= hi for p in PACKS.values())
