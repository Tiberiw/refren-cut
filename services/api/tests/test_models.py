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


def test_chat_answer_parses_flat_ops():
    from models import ChatAnswer, ChatRequest
    a = ChatAnswer.model_validate_json(
        '{"why": "w", "reply": "Done.", "ops": [{"clip": "c2", "op": "set_style", "value": "calm"},'
        ' {"clip": "all", "op": "swap_shot", "at": 3.5, "tags": ["crowd"], "count": 2}]}')
    assert a.ops[0].value == "calm" and a.ops[1].at == 3.5 and a.ops[1].tags == ["crowd"]
    assert a.ops[1].avoid_tags == [] and a.ops[0].key is None
    with pytest.raises(ValidationError):
        ChatAnswer.model_validate({"reply": "x", "ops": [{"clip": "c1", "op": "explode"}]})
    with pytest.raises(ValidationError):
        ChatRequest(message="")
    assert ChatRequest(message="hi").target == "all"


def test_chat_op_needs_its_value_and_key_and_coerces_bools():
    from models import ChatOp
    with pytest.raises(ValidationError, match="toggle_effect needs a value"):
        ChatOp(clip="all", op="toggle_effect", key="flash")
    with pytest.raises(ValidationError, match="adjust needs a key"):
        ChatOp(clip="c1", op="adjust", value="+0.2")
    assert ChatOp.model_validate({"clip": "c1", "op": "toggle_effect", "key": "flash", "value": False}).value == "false"
    assert ChatOp.model_validate({"clip": "c1", "op": "set_length", "value": 25}).value == "25"
    assert ChatOp(clip="c1", op="swap_shot", tags=["crowd"]).value is None
    assert ChatOp(clip="c1", op="make_variant").value is None


def test_chat_op_schema_sent_to_gemini_requires_every_field():
    """Gemini leaves optional fields out (it dropped `value` whenever it sent a `key`); required fields it must emit."""
    from models import ChatAnswer, ChatOp
    assert set(ChatOp.model_json_schema()["required"]) == set(ChatOp.model_fields)
    assert set(ChatAnswer.model_json_schema()["required"]) == {"why", "reply", "ops"}
