"""Lyric-derived symbolic object for the music visualizer (tasks/visualizer.md).

Gemini reads the whole lyrics and picks one object that carries the song's message (recorded with a one-sentence
mapping), then an image model draws it: isolated, subdued, on a near-black background. The composition blends it
into the dark scene with feathered edges, so no rectangle shows. Cached per lyrics; any failure means no symbol,
never a failed job.
"""

import hashlib
import json
import logging
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, field_validator

import config
from llm import Llm, load_prompt

log = logging.getLogger(__name__)

GENERIC = ("headphone", "microphone", "mic ", "speaker", "vinyl", "record player", "music note", "musical note",
           "neon sign", "abstract shape")
CACHE_VERSION = "2"  # bump when the prompt changes


class SymbolChoice(BaseModel):
    theme: str
    conflict: str
    symbol: str
    mapping: str
    image_prompt: str

    @field_validator("symbol")
    @classmethod
    def _not_generic(cls, v: str) -> str:
        low = f" {v.lower()} "
        if any(g in low for g in GENERIC):
            raise ValueError(f"'{v}' is a generic music visual; choose an object from the lyrics")
        if not v.strip():
            raise ValueError("symbol is empty")
        return v.strip()


def choose_symbol(llm: Llm, lyrics: str, debug_dir: Path) -> SymbolChoice:
    prompt = load_prompt("symbol", lyrics=lyrics.strip())
    return llm.generate_json(tag="symbol", prompt=prompt, schema=SymbolChoice, debug_dir=debug_dir)


def gemini_image(prompt: str, dst: Path) -> Path:
    """Draw `prompt` with the Gemini image model; writes the image to dst (PNG)."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    resp = client.models.generate_content(
        model=config.GEMINI_IMAGE_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(response_modalities=["IMAGE"],
                                           image_config=types.ImageConfig(aspect_ratio="1:1")),
    )
    for cand in resp.candidates or []:
        for part in cand.content.parts or []:
            if part.inline_data and part.inline_data.data:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if (part.inline_data.mime_type or "").endswith("png"):
                    dst.write_bytes(part.inline_data.data)
                    return dst
                raw = dst.with_suffix(".raw")  # the model often answers JPEG: store a real PNG
                raw.write_bytes(part.inline_data.data)
                subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw), str(dst)],
                               check=True)
                raw.unlink(missing_ok=True)
                return dst
    raise RuntimeError("the image model returned no image")


def make_symbol(llm: Llm, lyrics: str, out_dir: Path, debug_dir: Path, *,
                generate: Callable[[str, Path], Path] = gemini_image,
                cache_dir: Path | None = None) -> dict | None:
    """Choose and draw the song's symbol into out_dir/symbol.png; metadata in out_dir/analysis/symbol.json.
    Returns the metadata, or None when there are no lyrics or anything fails."""
    if not lyrics.strip():
        return None
    cache_dir = cache_dir or config.OUT / "cache" / "symbol"
    key = hashlib.sha1(f"{CACHE_VERSION}|{config.GEMINI_IMAGE_MODEL}|{lyrics.strip()}".encode()).hexdigest()[:16]
    cached_img, cached_meta = cache_dir / f"{key}.png", cache_dir / f"{key}.json"
    try:
        if cached_img.is_file() and cached_meta.is_file():
            meta = json.loads(cached_meta.read_text(encoding="utf-8"))
        else:
            choice = choose_symbol(llm, lyrics, debug_dir)
            log.info("Chosen symbol: %s. %s", choice.symbol, choice.mapping)
            cache_dir.mkdir(parents=True, exist_ok=True)
            generate(choice.image_prompt, cached_img)
            meta = {**choice.model_dump(), "image_model": config.GEMINI_IMAGE_MODEL}
            cached_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        out_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cached_img, out_dir / "symbol.png")
        (out_dir / "analysis").mkdir(parents=True, exist_ok=True)
        (out_dir / "analysis" / "symbol.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
        return meta
    except Exception as e:  # noqa: BLE001 - the visualizer works without a symbol
        log.warning("No symbol: %s", e)
        return None
