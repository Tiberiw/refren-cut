"""Real API calls. Run on purpose: uv run pytest -m live -q"""

import pytest

from llm import GeminiLlm
from models import PlanSet

pytestmark = pytest.mark.live


def test_gemini_returns_schema_json(tmp_path):
    prompt = ('Return JSON with one clip: why "test", part "chorus", start 47.21, length 30, style "hype", '
              'prefer_tags ["crowd"], reason "test", tiktok_caption "test #fyp".')
    ps = GeminiLlm().generate_json(tag="live", prompt=prompt, schema=PlanSet, debug_dir=tmp_path)
    assert ps.clips[0].part == "chorus"
