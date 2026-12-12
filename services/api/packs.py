"""Effect packs and colour looks. Each of a job's 4 clips gets its own pack and look (see editing-rules.md)."""

from pydantic import BaseModel

from models import Adjustment, CaptionStyle, EffectType, LookId, PackId, Transition


class Pack(BaseModel):
    punch: float                      # punch-in strength on every cut (0 = none: no bounce)
    transitions: list[Transition]     # cycled over the beat-4 cuts of the double-cut bars
    beat_effects: list[EffectType]    # on chorus snares, at most once every 4 bars
    build_zoom: bool                  # slow zoom-in over the 2–4 s before a chorus
    shake_on_vocal_peaks: bool
    shake_on_double: bool = False     # shake on the beat-3 cut of each double-cut bar


PACKS: dict[PackId, Pack] = {
    # No punch-in "bounce" on cuts (label feedback, 12 Dec). The double-cut bars carry the energy.
    # punch: zoom transition + shake in every double bar, build-up zoom before a chorus
    "punch": Pack(punch=0.0, transitions=["zoom"], beat_effects=[],
                  build_zoom=True, shake_on_vocal_peaks=False, shake_on_double=True),
    # flash / whip: flash and whip alternating + shake in the double bars, a rare flash/whip on a chorus snare
    "flash": Pack(punch=0.0, transitions=["flash", "whip"], beat_effects=["flash", "whip"],
                  build_zoom=False, shake_on_vocal_peaks=False, shake_on_double=True),
    # smooth / cinematic: a zoom on every other double bar, no shake, the build-up zoom carries the energy
    "cinematic": Pack(punch=0.0, transitions=["zoom", "none"], beat_effects=[],
                      build_zoom=True, shake_on_vocal_peaks=False),
    # minimal: straight cuts (the double cuts still give it rhythm)
    "minimal": Pack(punch=0.0, transitions=[], beat_effects=[],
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


# Caption look per draft: each pack has its own font, colours, size and case (label feedback: no hard-coded
# yellow; a draft is all CAPS or all lowercase, never mixed). Used when the user kept the default caption style.
CAPTION_LOOKS: dict[PackId, CaptionStyle] = {
    "punch": CaptionStyle(font="Anton", highlight="#FF2D95", text="#FFFFFF", outline="#000000",
                          text_case="upper", size_scale=1.0),
    "flash": CaptionStyle(font="Poppins Medium", highlight="#00E5FF", text="#FFFFFF", outline="#001018",
                          text_case="lower", size_scale=0.9),
    "cinematic": CaptionStyle(font="DM Serif Display", highlight="#FFC94A", text="#FFF6E0", outline="#2A1A00",
                              text_case="lower", size_scale=0.95),
    "minimal": CaptionStyle(font="Bebas Neue", highlight="#39FF14", text="#FFFFFF", outline="#000000",
                            text_case="upper", size_scale=0.85),
}


# Music-visualizer styles that are ready (tasks/visualizer.md), with their default raindrop amount.
# Keep in step with packages/composition/src/visualizer/styles.ts (ready: true).
# Draft order: A, B, C, D for the 4 drafts, E for the next variant. Styles are examples; add new ones here and
# in styles.ts. F has no reference yet and is never chosen.
VISUAL_RAIN: dict[str, float] = {"A": 0.75, "B": 0.0, "C": 0.0, "D": 0.1, "E": 0.25}
