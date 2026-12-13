"""Shared data contracts. `Project` mirrors packages/composition/src/types.ts field for field."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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
    weather: Literal["rain", "dry", "dust"] | None = None  # rain: the refraction lens; dry: texture only
    crimson: bool = False  # opening crimson wash
    grain: bool = False  # film grain
    accent: str | None = None  # impact-word colour picked from the generated image (no longer drawn: off-white only)
    accent_style: Literal["neon", "plain"] | None = None  # the accented word: neon cursive, or off-white cursive
    neon: str | None = None  # the neon colour when accent_style is "neon"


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


# ---------- TikTok benchmark ----------

class TikTokVideo(BaseModel):
    id: str
    url: str = ""
    author: str = ""
    caption: str = ""
    hashtags: list[str] = []
    views: int = 0
    likes: int = 0
    shares: int = 0
    comments: int = 0
    saves: int = 0
    duration: float = 0.0
    sound: str = ""
    posted: str = ""
    video_src: str | None = None    # Apify download URL
    cover_src: str | None = None
    mp4: str | None = None          # file name in the scan folder once downloaded
    cover: str | None = None


class VideoEdit(BaseModel):
    """What Gemini saw in one benchmark TikTok."""
    index: int
    hook_s: float                   # seconds until the hook (first strong sung line, drop or visual grab)
    part: Literal["chorus", "hook", "verse", "drop", "intro", "other"]
    cuts: int
    caption_words: float            # words per caption line on screen, 0 if none
    karaoke: bool
    text_hook: bool                 # a text overlay hook in the first seconds
    face_first_2s: bool
    format: Literal["performance", "camera_roll", "dance", "lipsync", "story", "other"]
    shot_tags: list[str] = []


class Measures(BaseModel):
    """Measured by code (measure.py), the same way for benchmark TikToks and for our own clips."""
    duration: float
    cuts: int
    cuts_per_s: float
    on_beat: float | None = None    # share of cuts within 0.1 s of a beat
    hook_s: float | None = None     # when the loudness first reaches 70% of its peak


class TrendRule(BaseModel):
    text: str
    winners: str
    others: str


class TopVideo(BaseModel):
    url: str
    author: str
    cover_url: str
    views: int
    engagement: float


class TrendBrief(BaseModel):
    query: str
    country: str
    scanned_at: str
    n_videos: int
    n_watched: int
    n_measured: int = 0
    rules: list[TrendRule] = []
    hashtags: list[str] = []
    top: list[TopVideo] = []
    profile: dict[str, float] = {}      # winners' measured means: cuts_per_s, on_beat, hook_s, duration


BenchmarkStatus = Literal["scanning", "watching", "done", "failed"]


class BenchmarkView(BaseModel):
    id: str
    status: BenchmarkStatus
    message: str = ""
    query: str
    country: str
    brief: TrendBrief | None = None


# ---------- planner ----------

class TrendEdit(BaseModel):
    """A TikTok trend version: cut at the benchmark winners' pace (still on beats) and at their length."""
    cut_every_s: float
    length: float


class ClipPlan(BaseModel):
    why: str
    part: Part
    start: float
    length: float
    style: Style
    prefer_tags: list[str] = []
    reason: str
    tiktok_caption: str
    trend: TrendEdit | None = None   # set by code on the trend versions (clips 4-5)


class PlanSet(BaseModel):
    clips: list[ClipPlan]


# ---------- clip chat (POST /jobs/{id}/chat) ----------

ChatOpName = Literal["move_moment", "set_length", "set_style", "set_pack", "set_look", "adjust", "toggle_effect",
                     "set_fade", "set_transition", "swap_shot", "set_caption_style", "set_tiktok_caption",
                     "make_variant"]


def _all_required(schema: dict) -> None:
    """In the JSON schema Gemini gets, every field is required (it omits optional ones); Python keeps defaults."""
    schema["required"] = list(schema.get("properties", {}))


_OP_NEEDS_VALUE = {"move_moment", "set_length", "set_style", "set_pack", "set_look", "adjust", "toggle_effect",
                   "set_fade", "set_transition", "set_caption_style", "set_tiktok_caption"}
_OP_NEEDS_KEY = {"adjust", "toggle_effect", "set_fade", "set_caption_style"}


class ChatOp(BaseModel):
    """One edit the chat asks for. `value` is always text (Gemini schemas handle one type best); code parses it.
    A missing value/key fails validation, so llm.generate_json retries with the reason."""
    model_config = ConfigDict(json_schema_extra=_all_required)

    clip: str                       # a clip id, or "all" (every clip of the message's target)
    op: ChatOpName
    value: str | None = None
    key: str | None = None
    at: float | None = None         # clip seconds (set_transition, swap_shot); None = every cut / by tags
    tags: list[str] = []
    avoid_tags: list[str] = []
    count: int | None = None

    @field_validator("value", mode="before")
    @classmethod
    def _text(cls, v: object) -> object:
        if isinstance(v, bool):
            return "true" if v else "false"
        return str(v) if isinstance(v, (int, float)) else v

    @model_validator(mode="after")
    def _complete(self) -> "ChatOp":
        if self.op in _OP_NEEDS_VALUE and (self.value is None or not str(self.value).strip()):
            raise ValueError(f"{self.op} needs a value")
        if self.op in _OP_NEEDS_KEY and not self.key:
            raise ValueError(f"{self.op} needs a key")
        return self


class ChatAnswer(BaseModel):
    model_config = ConfigDict(json_schema_extra=_all_required)

    why: str = ""
    reply: str
    ops: list[ChatOp] = []


class ChatTurn(BaseModel):
    role: Literal["user", "ai"]
    text: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    target: str = "all"             # "all" or a clip id
    history: list[ChatTurn] = []
    at: float | None = None         # the paused time of the target clip, if any


class ChatClipResult(BaseModel):
    clip_id: str
    version: int | None = None
    previous_version: int | None = None
    applied: list[str] = []
    failed: list[str] = []


class ChatResponse(BaseModel):
    reply: str
    results: list[ChatClipResult] = []


# ---------- job view (GET /jobs/{id}) ----------

StepKey = Literal["trends", "song", "lyrics", "footage", "plan", "render", "judge"]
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
    trend: bool = False                  # a TikTok trend version (clips 4-5 when the job has a benchmark)
    trend_fit: str | None = None         # "3/4": what the rendered trend version shares with the winners
    trend_notes: list[str] = []
    width: int = 1080  # the video's size: 1920x1080 for the generated visualizer
    height: int = 1920
    edited: bool = False  # a person (editor or chat) changed it after the AI made it
    version: int = 0      # its project.json version (the MP4 may still be rendering it)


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
    benchmark: BenchmarkView | None = None
