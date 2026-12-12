import pytest
from pydantic import ValidationError

from config import FONT_POOL, LIMITS
from models import CaptionStyle, Project


def test_caption_style_rejects_unknown_font():
    with pytest.raises(ValidationError):
        CaptionStyle(font="Comic Sans", highlight="#FFE500", text="#FFFFFF", outline="#000000")


def test_caption_style_rejects_bad_hex():
    with pytest.raises(ValidationError):
        CaptionStyle(font="Anton", highlight="yellow", text="#FFFFFF", outline="#000000")


def test_caption_style_default_is_poppins_extrabold():
    assert CaptionStyle().font == "Poppins ExtraBold"
    assert CaptionStyle().highlight == "#FFE500"


def test_project_roundtrip(sample_project_dict):
    assert Project.model_validate(sample_project_dict).model_dump(mode="json") == sample_project_dict


def test_project_rejects_unknown_effect_type(sample_project_dict):
    sample_project_dict["effects"][0]["type"] = "glitter"
    with pytest.raises(ValidationError):
        Project.model_validate(sample_project_dict)


def test_limits_loaded():
    assert LIMITS["ai_length"] == [20, 50]
    assert LIMITS["max_same_part"] == 3


def test_font_pool_has_playwrite_and_poppins():
    assert "Poppins ExtraBold" in FONT_POOL
    assert FONT_POOL["Playwrite RO"]["file"] == "PlaywriteRO-VF.ttf"
