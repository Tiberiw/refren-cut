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
# not immediately recognisable (tasks/visual-remediation-2.md): abstract, geometric or folded-paper forms
ABSTRACT = ("origami", "folded paper", "paper fold", "abstract", "geometric", "sculpture", "polyhedron")
CACHE_VERSION = "5"  # bump when the prompt changes

# Fixed composition rules appended to the model's prompts (tasks/visualizer.md, user feedback on the dark rose).
SCENE_RULES = (" Widescreen 16:9 landscape (1920x1080). Exactly one single object: not a container or group holding "
               "several items. Place it on the right side, inside 62-95% of the width, vertically centred; keep the "
               "left 60% calm, dark, empty negative space for lyrics. A continuous dark charcoal background, no floor "
               "line or horizon. The object clearly lit with soft, subdued light, few highlights. Nothing creepy, "
               "decaying or unsettling. No text, no letters.")
ARTWORK_RULES = (" Widescreen 16:9 landscape (1920x1080), the main subject centred so it can be cropped square. "
                 "Warm, appealing, well lit. Nothing creepy or unsettling. No text, no letters, no logos.")


class SymbolChoice(BaseModel):
    theme: str
    conflict: str
    symbol: str
    mapping: str
    image_prompt: str
    artwork_prompt: str = ""

    @field_validator("symbol")
    @classmethod
    def _not_generic(cls, v: str) -> str:
        low = f" {v.lower()} "
        if any(g in low for g in GENERIC):
            raise ValueError(f"'{v}' is a generic music visual; choose an object from the lyrics")
        if any(a in low for a in ABSTRACT):
            raise ValueError(f"'{v}' is abstract; choose one everyday object a viewer recognises at once")
        if not v.strip():
            raise ValueError("symbol is empty")
        return v.strip()


def choose_symbol(llm: Llm, lyrics: str, debug_dir: Path) -> SymbolChoice:
    prompt = load_prompt("symbol", lyrics=lyrics.strip())
    return llm.generate_json(tag="symbol", prompt=prompt, schema=SymbolChoice, debug_dir=debug_dir)


def accent_color(path: Path) -> str:
    """The impact-word colour for a generated image: its most vivid colour, lightened until it reads on a dark
    background. A grey image gives off-white."""
    import numpy as np

    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=64:36", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    px = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(float) / 255.0
    mx, mn = px.max(axis=1), px.min(axis=1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    score = sat * mx
    keep = (sat > 0.25) & (mx > 0.25)
    if not keep.any():
        return "#F2F2F2"
    top = px[keep][np.argsort(score[keep])[-max(1, keep.sum() // 10):]]
    c = top.mean(axis=0)
    for _ in range(20):  # lighten towards white until it reads (luma >= ~150/255)
        if 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] >= 0.6:
            break
        c = c + (1 - c) * 0.15
    return "#" + "".join(f"{int(round(v * 255)):02X}" for v in c)


def to_1920x1080(path: Path) -> Path:
    """Scale and centre-crop an image to exactly 1920x1080 (the model answers ~16:9, e.g. 1376x768), as PNG."""
    tmp = path.with_suffix(".tmp.png")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080", str(tmp)],
                   check=True)
    tmp.replace(path)
    return path


def gemini_image(prompt: str, dst: Path) -> Path:
    """Draw `prompt` with the Gemini image model; writes the image to dst (PNG)."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    resp = client.models.generate_content(
        model=config.GEMINI_IMAGE_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(response_modalities=["IMAGE"],
                                           image_config=types.ImageConfig(aspect_ratio="16:9")),
    )
    for cand in resp.candidates or []:
        for part in cand.content.parts or []:
            if part.inline_data and part.inline_data.data:
                dst.parent.mkdir(parents=True, exist_ok=True)
                raw = dst.with_suffix(".raw")  # often JPEG and ~16:9: store an exact 1920x1080 PNG
                raw.write_bytes(part.inline_data.data)
                subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw), str(dst)],
                               check=True)
                raw.unlink(missing_ok=True)
                return to_1920x1080(dst)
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
    cached_art = cache_dir / f"{key}.artwork.png"
    try:
        if cached_img.is_file() and cached_meta.is_file():
            meta = json.loads(cached_meta.read_text(encoding="utf-8"))
        else:
            choice = choose_symbol(llm, lyrics, debug_dir)
            log.info("Chosen symbol: %s. %s", choice.symbol, choice.mapping)
            cache_dir.mkdir(parents=True, exist_ok=True)
            generate(choice.image_prompt.strip() + SCENE_RULES, cached_img)
            try:  # the CD artwork (jewel-case style); without it the case shows the scene image
                generate((choice.artwork_prompt or choice.image_prompt).strip() + ARTWORK_RULES, cached_art)
            except Exception as e:  # noqa: BLE001
                log.warning("No artwork: %s", e)
            meta = {**choice.model_dump(), "image_model": config.GEMINI_IMAGE_MODEL}
            cached_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        out_dir.mkdir(parents=True, exist_ok=True)
        if "accent" not in meta:
            try:
                meta = {**meta, "accent": accent_color(cached_img)}
            except Exception as e:  # noqa: BLE001 - no accent colour: the lyrics stay off-white
                log.warning("No accent colour: %s", e)
        shutil.copyfile(cached_img, out_dir / "symbol.png")
        if cached_art.is_file():
            shutil.copyfile(cached_art, out_dir / "artwork.png")
            meta = {**meta, "artwork": "artwork.png"}
        (out_dir / "analysis").mkdir(parents=True, exist_ok=True)
        (out_dir / "analysis" / "symbol.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
        return meta
    except Exception as e:  # noqa: BLE001 - the visualizer works without a symbol
        log.warning("No symbol: %s", e)
        return None
