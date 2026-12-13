"""HTTP API: create jobs, report progress, serve files."""

import json
import shutil
from pathlib import Path
from typing import Annotated, Any

from fastapi import BackgroundTasks, FastAPI, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, ValidationError

import benchmark
import chat
import config
import edits
import jobs
import lyrics as lyrics_mod
import pipeline
from models import BenchmarkView, CaptionStyle, ChatRequest, ChatResponse, JobView, Project

SONG_TYPES = {".wav", ".mp3"}
FOOTAGE_TYPES = {".mp4", ".mov"}

app = FastAPI(title="Refrencut API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


start_pipeline = pipeline.run_job   # tests replace this with a no-op


def _bad(msg: str, code: int = 400) -> HTTPException:
    return HTTPException(status_code=code, detail=msg)


def _safe_child(folder: Path, name: str) -> Path:
    """Resolve `name` inside `folder`, refusing anything that escapes it."""
    p = (folder / name).resolve()
    if folder.resolve() not in p.parents:
        raise _bad(f"Invalid file name: {name}")
    return p


def _parse_caption_style(raw: str | None) -> CaptionStyle:
    if not raw:
        return CaptionStyle()
    try:
        return CaptionStyle(**json.loads(raw))
    except (ValidationError, json.JSONDecodeError, TypeError) as e:
        msg = "; ".join(err["msg"] for err in e.errors()) if isinstance(e, ValidationError) else str(e)
        raise _bad(f"Invalid caption style: {msg}", 422) from e


def _parse_visual(styles: str | None, placement: str | None) -> tuple[list[str], str | None]:
    """Visualizer picks from the New job form: comma-separated ready styles, and beside | behind | auto."""
    import packs
    picked = [x.strip().upper() for x in (styles or "").split(",") if x.strip()]
    for x in picked:
        if x not in packs.VISUAL_RAIN:
            if x in ("A", "B", "C", "D", "E", "F"):
                raise _bad(f"Style {x} has no reference yet. Choose another style.")
            raise _bad(f"Unknown visualizer style {x}")
    p = (placement or "auto").strip().lower()
    if p not in ("auto", "beside", "behind"):
        raise _bad("Symbol placement must be beside, behind or auto")
    return picked, None if p == "auto" else p


@app.post("/jobs")
async def create_job(
    background: BackgroundTasks,
    clip_length: Annotated[int, Form()],
    song: UploadFile | None = None,
    lyrics: Annotated[str | None, Form()] = None,
    lyrics_file: UploadFile | None = None,
    footage: list[UploadFile] | None = None,
    caption_style: Annotated[str | None, Form()] = None,
    library_song: Annotated[str | None, Form()] = None,
    library_lyrics: Annotated[str | None, Form()] = None,
    library_footage: Annotated[list[str] | None, Form()] = None,
    visual_styles: Annotated[str | None, Form()] = None,
    symbol_placement: Annotated[str | None, Form()] = None,
    benchmark_id: Annotated[str | None, Form()] = None,
) -> dict:
    lo, hi = config.LIMITS["user_length"]
    if not lo <= clip_length <= hi:
        raise _bad(f"Clip length must be between {lo} and {hi} seconds", 422)
    style = _parse_caption_style(caption_style)
    picked_styles, placement = _parse_visual(visual_styles, symbol_placement)
    if benchmark_id and not benchmark.get(benchmark_id):
        raise _bad("Unknown TikTok benchmark. Scan again.", 422)
    if jobs.running():
        raise _bad("A job is already running. Wait for it to finish.", 409)

    # --- collect inputs (uploads, or names from library/) ---
    lib = config.LIBRARY
    if library_song:
        song_src = _safe_child(lib / "songs", library_song)
        song_name, song_bytes = song_src.name, None
    elif song:
        song_name, song_bytes, song_src = song.filename or "", await song.read(), None
    else:
        raise _bad("Add a song (.wav or .mp3)")
    if Path(song_name).suffix.lower() not in SONG_TYPES:
        raise _bad("The song must be a .wav or .mp3 file")

    if lyrics and lyrics.strip():
        lyrics_text = lyrics
    elif lyrics_file:
        lyrics_text = (await lyrics_file.read()).decode("utf-8-sig")
    elif library_lyrics:
        lyrics_text = _safe_child(lib / "lyrics", library_lyrics).read_text(encoding="utf-8-sig")
    else:
        lyrics_text = ""
    if not lyrics_text.strip():
        raise _bad("Add the song's lyrics")

    footage_items: list[tuple[str, bytes | None, Path | None]] = []
    for name in library_footage or []:
        p = _safe_child(lib / "footage", name)
        footage_items.append((p.name, None, p))
    for f in footage or []:
        footage_items.append((f.filename or "", await f.read(), None))
    # No footage is fine: the job makes music-visualizer reels (tasks/visualizer.md).
    for name, _, _ in footage_items:
        if Path(name).suffix.lower() not in FOOTAGE_TYPES:
            raise _bad(f"Footage must be .mp4 or .mov: {name}")

    # --- save to data/<job_id>/ ---
    job = jobs.create_job(clip_length=clip_length, caption_style=style, visual_styles=picked_styles,
                          symbol_placement=placement, benchmark_id=benchmark_id or None)
    d = config.DATA / job.id
    (d / "footage").mkdir(parents=True)
    song_dst = d / f"song{Path(song_name).suffix.lower()}"
    if song_src:
        shutil.copyfile(song_src, song_dst)
    else:
        song_dst.write_bytes(song_bytes or b"")
    (d / "lyrics.txt").write_text(lyrics_mod.normalise(lyrics_text), encoding="utf-8")
    for name, body, src in footage_items:
        dst = d / "footage" / Path(name).name
        if src:
            pipeline.link_or_copy(src, dst)  # library footage: a link, not a 4.7 GB copy per job
        else:
            dst.write_bytes(body or b"")

    background.add_task(start_pipeline, job)
    return {"job_id": job.id}


@app.get("/jobs/{job_id}", response_model=JobView)
def get_job(job_id: str) -> JobView:
    job = jobs.get(job_id)
    if not job:
        raise _bad("Job not found", 404)
    if job.status in ("done", "failed"):
        jobs.save(job)  # survives an API restart (the demo tabs never show "Job not found")
    return jobs.view(job)


# ---------- editor ----------

edit_services = edits.real_services  # tests swap in fakes


def _job_clip(job_id: str, clip_id: str) -> jobs.Job:
    job = jobs.get(job_id)
    if not job:
        raise _bad("Job not found", 404)
    if clip_id not in job.clips or not (edits.clip_dir(job_id, clip_id) / "project.json").is_file():
        raise _bad("Clip not found", 404)
    return job


class ActionBody(BaseModel):
    value: Any = None


@app.get("/jobs/{job_id}/clips/{clip_id}/project", response_model=Project)
def get_project(job_id: str, clip_id: str) -> Project:
    _job_clip(job_id, clip_id)
    return edits.load_project(job_id, clip_id)


@app.put("/jobs/{job_id}/clips/{clip_id}/project", response_model=Project)
def save_project(job_id: str, clip_id: str, project: Project) -> Project:
    job = _job_clip(job_id, clip_id)
    if project.job_id != job_id or project.clip_id != clip_id:
        raise _bad("This project belongs to another clip")
    return edits.save(edit_services(), job, clip_id, project)


@app.post("/jobs/{job_id}/clips/{clip_id}/actions/{name}", response_model=Project)
def clip_action(job_id: str, clip_id: str, name: str, body: ActionBody) -> Project:
    job = _job_clip(job_id, clip_id)
    if name not in ("move_moment", "set_length", "set_style", "set_pack", "reset", "restore"):
        raise _bad(f"Unknown action {name}", 404)
    try:
        if name == "restore":  # undo from the chat: the old version, saved on top and re-rendered
            return edits.save(edit_services(), job, clip_id, edits.restore(job_id, clip_id, body.value))
        return edits.run_action(edit_services(), job_id, clip_id, name, body.value)
    except edits.EditError as e:
        raise _bad(str(e), 422) from None
    except FileNotFoundError as e:
        raise _bad(str(e), 409) from None


@app.post("/jobs/{job_id}/clips/{clip_id}/variant")
def make_variant(job_id: str, clip_id: str) -> dict:
    job = _job_clip(job_id, clip_id)
    try:
        return {"clip_id": edits.make_variant(edit_services(), job, clip_id)}
    except FileNotFoundError as e:
        raise _bad(str(e), 409) from None


_chat_llm = None


def chat_llm():
    """The Gemini client for the clip chat, made on first use (tests swap this function)."""
    global _chat_llm
    if _chat_llm is None:
        from llm import GeminiLlm
        _chat_llm = GeminiLlm()
    return _chat_llm


@app.post("/jobs/{job_id}/chat", response_model=ChatResponse)
def clip_chat(job_id: str, req: ChatRequest) -> ChatResponse:
    job = jobs.get(job_id)
    if not job:
        raise _bad("Job not found", 404)
    if job.status != "done":
        raise _bad("The chat opens when all clips are done", 409)
    if req.target != "all" and req.target not in job.clips:
        raise _bad(f"Unknown clip {req.target}")
    if req.target != "all" and not chat.has_project(job, req.target):
        raise _bad("This clip couldn't be built, so there is nothing to change", 409)
    try:
        return chat.run_chat(chat_llm(), edit_services(), job, req)
    except chat.ChatBusy as e:
        raise _bad(str(e), 409) from None
    except FileNotFoundError as e:
        raise _bad(str(e), 409) from None


@app.get("/jobs/{job_id}/clips/{clip_id}/download")
def download_clip(job_id: str, clip_id: str) -> FileResponse:
    p = _safe_child(config.OUT / job_id, f"{clip_id}/clip.mp4")
    if not p.is_file():
        raise _bad("Clip not found", 404)
    return FileResponse(p, media_type="video/mp4", filename=f"refrencut-{job_id}-{clip_id}.mp4")


# ---------- TikTok benchmark ----------

benchmark_services = None  # None = the real Apify + Gemini scan; tests swap in fakes


class BenchmarkBody(BaseModel):
    query: str
    country: str = benchmark.DEFAULT_COUNTRY
    force: bool = False


@app.post("/benchmark", response_model=BenchmarkView)
def start_benchmark(body: BenchmarkBody) -> BenchmarkView:
    try:
        return benchmark.start(body.query, body.country, body.force, services=benchmark_services)
    except ValueError as e:
        raise _bad(str(e), 422) from None


@app.get("/benchmark/{scan_id}", response_model=BenchmarkView)
def get_benchmark(scan_id: str) -> BenchmarkView:
    view = benchmark.get(scan_id)
    if not view:
        raise _bad("Benchmark not found", 404)
    return view


@app.get("/benchmark/{scan_id}/files/{path:path}")
def benchmark_file(scan_id: str, path: str) -> FileResponse:
    if not benchmark.get(scan_id):
        raise _bad("Benchmark not found", 404)
    p = _safe_child(benchmark.folder(scan_id), path)
    if not p.is_file():
        raise _bad("File not found", 404)
    return FileResponse(p)


@app.get("/demo")
def demo(kind: str = "edit") -> dict:
    """The finished demo job, for the Load demo button (scripts/demo-job.sh writes its id to out/demo-job.txt), or
    with kind=visualizer the finished visualizer demo, for the Visualizer demo button
    (scripts/demo-visualizer-job.sh writes out/demo-visualizer-job.txt)."""
    f = config.OUT / ("demo-visualizer-job.txt" if kind == "visualizer" else "demo-job.txt")
    job_id = f.read_text(encoding="utf-8").strip() if f.is_file() else ""
    job = jobs.get(job_id) if job_id else None
    return {"job_id": job.id if job and job.status == "done" else None}


@app.get("/library")
def library() -> dict:
    def names(sub: str) -> list[str]:
        folder = config.LIBRARY / sub
        return sorted(p.name for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []

    footage = names("footage")
    return {"songs": names("songs"), "lyrics": names("lyrics"), "footage": footage,
            "footage_seconds": {n: _footage_seconds(config.LIBRARY / "footage" / n) for n in footage}}


_SECONDS: dict[tuple[str, int, int], float] = {}


def _footage_seconds(p: Path) -> float:
    """A library clip's length (for the New job form's under-20 s warning), remembered per file version."""
    from analysis import media
    st = p.stat()
    key = (str(p), st.st_size, int(st.st_mtime))
    if key not in _SECONDS:
        try:
            _SECONDS[key] = round(float(media.probe_duration(p)), 2)
        except Exception:  # noqa: BLE001 - an unreadable file counts as no footage
            _SECONDS[key] = 0.0
    return _SECONDS[key]


@app.get("/library/lyrics/{name}")
def library_lyrics(name: str) -> dict:
    """Text of one lyrics file from library/lyrics (for "Load demo"), normalised like an upload."""
    path = _safe_child(config.LIBRARY / "lyrics", name)
    if not path.is_file():
        raise HTTPException(404, f"No lyrics file named {name}")
    return {"name": name, "text": lyrics_mod.normalise(path.read_text(encoding="utf-8-sig"))}


@app.get("/fonts.json")
def fonts_json() -> FileResponse:
    return FileResponse(config.FONTS / "fonts.json")


@app.get("/fonts/{name}")
def font_file(name: str) -> FileResponse:
    p = _safe_child(config.FONTS, name)
    if not p.is_file():
        raise _bad("Font not found", 404)
    return FileResponse(p)


@app.get("/files/{job_id}/{path:path}")
def job_file(job_id: str, path: str) -> FileResponse:
    p = _safe_child(config.OUT / job_id, path)
    if not p.is_file():
        raise _bad("File not found", 404)
    return FileResponse(p)
