"""Effect packs and colour looks. Each of a job's 4 clips gets its own pack and look (see editing-rules.md)."""

from pydantic import BaseModel

from models import Adjustment, EffectType, LookId, PackId, Transition


class Pack(BaseModel):
    punch: float                      # punch-in strength on every cut (0 = none)
    transitions: list[Transition]     # cycled per cut
    beat_effects: list[EffectType]    # alternated on snares inside choruses, at most one per bar
    build_zoom: bool                  # slow zoom-in over the 2–4 s before a chorus
    shake_on_vocal_peaks: bool


PACKS: dict[PackId, Pack] = {
    # Don't overuse effects (label feedback, 12 Dec): no punch-in "bounce" on cuts, no shake.
    # punch: a zoom transition every 4th cut, build-up zoom before a chorus
    "punch": Pack(punch=0.0, transitions=["zoom", "none", "none", "none"], beat_effects=[],
                  build_zoom=True, shake_on_vocal_peaks=False),
    # flash / whip: a flash or whip every 4th cut, a rare flash/whip on a chorus snare (once every 4 bars)
    "flash": Pack(punch=0.0, transitions=["flash", "none", "none", "none", "whip", "none", "none", "none"],
                  beat_effects=["flash", "whip"], build_zoom=False, shake_on_vocal_peaks=False),
    # smooth / cinematic: straight cuts, the build-up zoom carries the energy
    "cinematic": Pack(punch=0.0, transitions=["none"], beat_effects=[],
                      build_zoom=True, shake_on_vocal_peaks=False),
    # minimal: clean cuts only
    "minimal": Pack(punch=0.0, transitions=["none"], beat_effects=[],
                    build_zoom=False, shake_on_vocal_peaks=False),
}

LOOKS: dict[LookId, Adjustment] = {
    "punchy": Adjustment(exposure=0.05, contrast=0.3, saturation=0.25, temperature=0.0, vignette=0.15, grain=0.0),
    "cold": Adjustment(exposure=0.0, contrast=0.15, saturation=-0.1, temperature=-0.3, vignette=0.25, grain=0.05),
    "film": Adjustment(exposure=-0.05, contrast=0.15, saturation=-0.15, temperature=0.1, vignette=0.35, grain=0.35),
    "warm": Adjustment(exposure=0.05, contrast=0.1, saturation=0.1, temperature=0.3, vignette=0.2, grain=0.05),
}

_ORDER: list[tuple[PackId, LookId]] = [
    ("punch", "punchy"), ("flash", "cold"), ("cinematic", "film"), ("minimal", "warm"),
]


def assign(index: int) -> tuple[PackId, LookId]:
    """Clip index → (pack, look). Variants (index ≥ 4) keep rotating."""
    return _ORDER[index % len(_ORDER)]
