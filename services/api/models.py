"""Shared data contracts. `Project` mirrors packages/composition/src/types.ts field for field."""

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from config import FONT_POOL

Part = Literal["prechorus_chorus", "chorus", "hook", "verse", "bridge"]
Style = Literal["calm", "normal", "hype"]
PackId = Literal["punch", "flash", "cinematic", "minimal"]
LookId = Literal["warm", "cold", "punchy", "film"]
EffectType = Literal["punch_in", "flash", "whip", "shake", "build_zoom"]
Transition = Literal["none", "flash", "whip", "zoom", "fade"]  # fade: a slow crossfade (collage)

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


# ---------- project.json ----------

class CaptionStyle(BaseModel):
    font: str = "Poppins ExtraBold"
    highlight: str = "#FFE500"
    text: str = "#FFFFFF"
    outline: str = "#000000"
    # Each draft is all CAPS or all lowercase (never mixed), at its own size.
    text_case: Literal["upper", "lower"] = "upper"
    size_scale: float = Field(default=1.0, ge=0.5, le=1.5)

    @field_validator("font")
    @classmethod
    def _known_font(cls, v: str) -> str:
        if v not in FONT_POOL:
            raise ValueError(f"Unknown font '{v}'. Choose one of: {', '.join(FONT_POOL)}")
        return v

    @field_validator("highlight", "text", "outline")
    @classmethod
    def _hex(cls, v: str) -> str:
        if not _HEX.match(v):
            raise ValueError(f"'{v}' is not a colour like #RRGGBB")
        return v


class Adjustment(BaseModel):
    exposure: float = 0.0
    contrast: float = 0.0
    saturation: float = 0.0
    temperature: float = 0.0
    vignette: float = 0.0
    grain: float = 0.0


class ShotPlacement(BaseModel):
    id: str
    shot_ref: str
    clip_t: float
    length: float
    footage: str
    footage_start: float
    footage_duration: float
    speed: float = 1.0
    frame_blend: bool = False
    crop_x: float = 0.5
    crop_y: float = 0.5
    punch: float = 0.0
    transition_in: Transition = "none"


class Effect(BaseModel):
    id: str
    t: float
    type: EffectType
    duration: float
    intensity: float


class Word(BaseModel):
    w: str
    start: float
    end: float


class CaptionLine(BaseModel):
    id: str
    words: list[Word]
    y: float


class Audio(BaseModel):
    src: str
    fade_in: float = 0.0
    fade_out: float = 0.0


class Section(BaseModel):
    start: float
    end: float
    label: str


class Markers(BaseModel):
    beats: list[float] = []
    downbeats: list[float] = []
    kicks: list[float] = []
    snares: list[float] = []
    vocal_peaks: list[float] = []
    sections: list[Section] = []


class Meta(BaseModel):
    reason: str = ""
    tiktok_caption: str = ""
    score: float | None = None
    ai_pick: bool = False
    variant_of: str | None = None
    edited_by: Literal["ai", "human"] = "ai"


def _all_effects_on() -> dict[str, bool]:
    return {"punch_in": True, "flash": True, "whip": True, "shake": True, "build_zoom": True}


VisualStyle = Literal["A", "B", "C", "D", "E", "F"]
VisualMode = Literal["visualizer", "collage", "overlay"]


class Visual(BaseModel):
    """Music-visualizer mode (tasks/visualizer.md). Style F has no reference yet and is never rendered."""
    style: VisualStyle = "A"
    mode: VisualMode = "visualizer"
    rain: float = Field(default=0.5, ge=0.0, le=1.0)
    symbol: str | None = None  # lyric-derived object image, relative to out/<job>/ (e.g. "symbol.png")
    placement: Literal["beside", "behind"] | None = None  # missing: by aspect ratio (composition)
    artwork: str | None = None  # generated CD/cover artwork from the lyrics, relative to out/<job>/
    # the generated 16:9 visualizer's tree of choices (docs/superpowers/specs/2026-12-13-visualizer-variants-design.md);
    # None on the 9:16 footage modes, which keep `style`
    typography: Literal["serif", "caps"] | None = None
    object: Literal["colour", "mono", "cd"] | None = None
    weather: Literal["rain", "dust"] | None = None
    crimson: bool = False  # opening crimson wash
    grain: bool = False  # film grain
    accent: str | None = None  # impact-word colour picked from the generated image


class Project(BaseModel):
    version: int = 0
    job_id: str
    clip_id: str
    song_start: float
    length: float
    fps: Literal[30] = 30
    width: Literal[1080, 1920] = 1080  # 1080×1920 clips; 1920×1080 only for the generated 16:9 visualizer
    height: Literal[1920, 1080] = 1920
    part: Part
    style: Style
    pack: PackId
    look: LookId
    seed: int = 0
    caption_style: CaptionStyle = Field(default_factory=CaptionStyle)
    adjustment: Adjustment = Field(default_factory=Adjustment)
    shots: list[ShotPlacement]
    effects: list[Effect] = []
    effects_enabled: dict[EffectType, bool] = Field(default_factory=_all_effects_on)
    captions: list[CaptionLine] = []
    audio: Audio
    markers: Markers = Field(default_factory=Markers)
    meta: Meta = Field(default_factory=Meta)
    visual: Visual | None = None

    @model_validator(mode="after")
    def _frame(self) -> "Project":
        if (self.width, self.height) not in ((1080, 1920), (1920, 1080)):
            raise ValueError("A project is 1080×1920, or 1920×1080 for the generated visualizer")
        return self


# ---------- analysis ----------

class SongAnalysis(BaseModel):
    bpm: float
    duration: float
    beats: list[float]
    beat_positions: list[int]   # 1..4 within the bar, one per beat
    downbeats: list[float]
    sections: list[Section] = []
    peaks: list[float] = []     # waveform for the UI, 0..1


class WordTiming(BaseModel):
    w: str
    start: float
    end: float
    line: int                   # index into lyrics.lines()


class Shot(BaseModel):
    id: str
    footage: str                # file name of the original footage (proxy has the same name)
    start: float
    end: float
    score: float
    subject_x: float = 0.5
    tags: list[str] = []


class Moment(BaseModel):
    start: float
    part: Part
    lyric: str
    energy: float


# ---------- planner ----------

class ClipPlan(BaseModel):
    why: str
    part: Part
    start: float
    length: float
    style: Style
    prefer_tags: list[str] = []
    reason: str
    tiktok_caption: str


class PlanSet(BaseModel):
    clips: list[ClipPlan]


# ---------- job view (GET /jobs/{id}) ----------

StepKey = Literal["song", "lyrics", "footage", "plan", "render", "judge"]
StepState = Literal["pending", "active", "done", "skipped"]
JobStatus = Literal["analysing", "planning", "rendering", "judging", "done", "failed"]
ClipStatus = Literal["planned", "rendering", "ready", "updating", "failed"]


class StepView(BaseModel):
    key: StepKey
    label: str
    state: StepState = "pending"


class LogLine(BaseModel):
    t: float
    msg: str


class SongView(BaseModel):
    duration: float
    peaks: list[float]
    beats: list[float]
    sections: list[Section]


class ShotView(BaseModel):
    id: str
    thumb_url: str
    score: float
    tags: list[str]
    footage: str
    start: float
    end: float


class ClipView(BaseModel):
    clip_id: str
    status: ClipStatus
    video_url: str | None = None
    part: Part
    length: float
    ai_pick: bool = False
    score: float | None = None
    reason: str = ""
    tiktok_caption: str = ""
    variant_of: str | None = None
    width: int = 1080  # the video's size: 1920x1080 for the generated visualizer
    height: int = 1920


class JobView(BaseModel):
    id: str
    status: JobStatus
    error: str | None = None
    steps: list[StepView]
    log: list[LogLine]
    song: SongView | None = None
    shots: list[ShotView] = []
    moments: list[Moment] = []
    clips: list[ClipView] = []
    sorted: bool = False
    caption_style: CaptionStyle
    looks: dict[LookId, Adjustment] = {}
