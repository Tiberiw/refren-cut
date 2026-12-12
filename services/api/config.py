"""Paths, environment and shared limits. Everything is relative to the repo root."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
OUT = ROOT / "out"
FONTS = ROOT / "fonts"
LIBRARY = ROOT / "library"
PROMPTS = Path(__file__).resolve().parent / "prompts"

LIMITS: dict = json.loads((ROOT / "shared" / "limits.json").read_text(encoding="utf-8"))

FONT_POOL: dict[str, dict] = {
    f["family"]: f for f in json.loads((FONTS / "fonts.json").read_text(encoding="utf-8"))["fonts"]
}

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN", "")
RENDER_URL = os.getenv("RENDER_URL", "http://localhost:3100")
API_BASE = os.getenv("API_BASE", "http://localhost:8000")
APIFY_TOKEN = os.getenv("APIFY_TOKEN") or os.getenv("APIFY_API_KEY", "")
APIFY_ACTOR = os.getenv("APIFY_ACTOR", "clockworks~tiktok-scraper")
