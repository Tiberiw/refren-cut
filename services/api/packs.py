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
    # punchy zoom: hard punch-ins, zoom cuts, punch-in on chorus snares, shake on vocal shouts
    "punch": Pack(punch=0.12, transitions=["zoom", "none"], beat_effects=["punch_in"],
                  build_zoom=True, shake_on_vocal_peaks=True),
    # flash / whip: light punch, a flash or whip on every other cut, flash/whip alternating on chorus snares
    "flash": Pack(punch=0.06, transitions=["flash", "none", "whip", "none"], beat_effects=["whip", "flash"],
                  build_zoom=False, shake_on_vocal_peaks=True),
    # smooth / cinematic: gentle punch, straight cuts, the build-up zoom carries the energy
    "cinematic": Pack(punch=0.04, transitions=["none"], beat_effects=[],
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
