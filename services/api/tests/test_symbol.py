import json

import pytest

from analysis import symbol as sym
from fakes import FakeLlm

LYRICS = "Te-ai săturat de scuze,\nHusa telefonului s-a îndrăgostit de poza ta\nPoți să mă ștergi din trecut"


ALTS = [{"symbol": "an oversized grey sweatshirt", "mapping": "The sweatshirt she kept.",
         "image_prompt": "an oversized grey sweatshirt, dark background"},
        {"symbol": "a single fading photograph", "mapping": "The past he wants erased.",
         "image_prompt": "a single fading photograph, dark background"}]


def answer(obj="a cracked phone case holding a faded photo", alternatives=None, **kw):
    return json.dumps({"theme": "regret after a breakup", "conflict": "wanting to be forgiven vs being erased",
                       "symbol": obj, "mapping": "The case kept her photo even after she erased him.",
                       "image_prompt": f"{obj}, dark background, soft ambient light",
                       "artwork_prompt": "an album cover for a song about apologies",
                       "alternatives": ALTS if alternatives is None else alternatives, **kw})


def test_choice_reads_the_whole_lyrics_and_keeps_the_mapping(tmp_path):
    llm = FakeLlm([answer()])
    c = sym.choose_symbol(llm, LYRICS, tmp_path)
    assert c.symbol == "a cracked phone case holding a faded photo"
    assert "erased" in c.mapping
    assert "Husa telefonului" in llm.prompts[0] and "Poți să mă ștergi" in llm.prompts[0]
    assert (tmp_path / "symbol.prompt.md").is_file() and (tmp_path / "symbol.response.json").is_file()


def test_generic_music_props_are_refused_and_asked_again(tmp_path):
    llm = FakeLlm([answer("a glowing microphone"), answer()])
    c = sym.choose_symbol(llm, LYRICS, tmp_path)
    assert "phone case" in c.symbol and len(llm.prompts) == 2


def test_no_lyrics_no_symbol_and_no_call(tmp_path):
    calls = []
    out = sym.make_symbol(FakeLlm([]), "   \n", tmp_path / "job", tmp_path / "debug",
                          generate=lambda prompt, dst: calls.append(prompt))
    assert out is None and calls == []


def test_three_different_objects_each_drawn_fresh_for_every_job(tmp_path):
    """User, 13 Dec: each image draft gets a different object, and every job draws new images (no cache)."""
    made = []

    def generate(prompt, dst):
        made.append(prompt)
        dst.write_bytes(prompt.encode()[:40])
        return dst

    for job in ("j1", "j2"):
        res = sym.make_symbol(FakeLlm([answer()]), LYRICS, tmp_path / job, tmp_path / job / "debug",
                              generate=generate)
        assert res is not None and res["artwork"] == "artwork.png"
        files = [x["file"] for x in res["symbols"]]
        assert files == ["symbol.png", "symbol-2.png", "symbol-3.png"]
        assert all((tmp_path / job / f).is_file() for f in files) and (tmp_path / job / "artwork.png").is_file()
        assert [x["symbol"] for x in res["symbols"]] == ["a cracked phone case holding a faded photo",
                                                         "an oversized grey sweatshirt", "a single fading photograph"]
        meta = json.loads((tmp_path / job / "analysis" / "symbol.json").read_text(encoding="utf-8"))
        assert len(meta["symbols"]) == 3 and meta["symbol"].startswith("a cracked phone case")
    assert len(made) == 8  # 3 scenes + the CD artwork, again for the second job


def test_a_failed_alternative_leaves_the_others(tmp_path):
    def generate(prompt, dst):
        if "sweatshirt" in prompt:
            raise RuntimeError("quota")
        dst.write_bytes(b"png")
        return dst

    res = sym.make_symbol(FakeLlm([answer()]), LYRICS, tmp_path / "j", tmp_path / "d", generate=generate)
    assert [x["symbol"] for x in res["symbols"]] == ["a cracked phone case holding a faded photo",
                                                     "a single fading photograph"]


def test_alternatives_must_be_different_allowed_objects(tmp_path):
    same = [{**ALTS[0], "symbol": "a cracked phone case holding a faded photo"}, ALTS[1]]
    llm = FakeLlm([answer(alternatives=same), answer()])
    assert len(sym.choose_symbol(llm, LYRICS, tmp_path).alternatives) == 2 and len(llm.prompts) == 2
    bad = [{**ALTS[0], "symbol": "an origami crane"}, ALTS[1]]
    llm = FakeLlm([answer(alternatives=bad), answer()])
    assert sym.choose_symbol(llm, LYRICS, tmp_path).alternatives[0].symbol == "an oversized grey sweatshirt"


def test_a_failed_image_means_no_symbol_not_a_failed_job(tmp_path):
    def generate(prompt, dst):
        raise RuntimeError("quota")

    assert sym.make_symbol(FakeLlm([answer()]), LYRICS, tmp_path / "j", tmp_path / "d", generate=generate) is None


def test_the_scene_prompt_enforces_the_16_9_layout_and_a_lit_not_creepy_object(tmp_path):
    prompts = []

    def generate(prompt, dst):
        prompts.append(prompt)
        dst.write_bytes(b"png")
        return dst

    sym.make_symbol(FakeLlm([answer()]), LYRICS, tmp_path / "j", tmp_path / "d", generate=generate)
    scene, artwork = prompts[0], prompts[-1]
    assert "16:9" in scene and "right" in scene and "left" in scene
    assert "clearly lit" in scene and "creepy" in scene  # 'not creepy' (user feedback on the dark rose)
    assert "16:9" in artwork and "no text" in artwork.lower()


def test_generated_images_are_exactly_1920x1080(tmp_path):
    import subprocess
    src = tmp_path / "raw.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=1376x768", "-frames:v", "1",
                    str(src)], check=True)
    out = sym.to_1920x1080(src)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            str(out)], capture_output=True, text=True, check=True).stdout.strip()
    assert probe == "1920,1080"


def test_accent_colour_is_the_images_vivid_colour_made_readable(tmp_path):
    import subprocess
    src = tmp_path / "scene.png"  # a dark frame with a deep pink object on the right
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x101014:s=320x180",
                    "-vf", "drawbox=x=220:y=60:w=60:h=60:color=0xB0306A:t=fill", "-frames:v", "1", str(src)], check=True)
    hexc = sym.accent_color(src)
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    assert r > g and r > b  # pink, not the dark background
    assert 0.2126 * r + 0.7152 * g + 0.0722 * b >= 140  # light enough to read on dark


def test_accent_colour_of_a_grey_image_falls_back_to_off_white(tmp_path):
    import subprocess
    src = tmp_path / "grey.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=160x90", "-frames:v", "1",
                    str(src)], check=True)
    assert sym.accent_color(src) == "#F2F2F2"


def test_the_scene_prompt_asks_for_one_single_object_not_a_container_of_items(tmp_path):
    prompts = []

    def generate(prompt, dst):
        prompts.append(prompt)
        dst.write_bytes(b"png")
        return dst

    sym.make_symbol(FakeLlm([answer()]), LYRICS, tmp_path / "j", tmp_path / "d", generate=generate)
    assert "one single" in prompts[0].lower() and "container" in prompts[0].lower()


def test_abstract_or_origami_objects_are_refused_and_asked_again(tmp_path):
    """tasks/visual-remediation-2.md: one immediately recognisable object, not an abstract or folded-paper form."""
    llm = FakeLlm([answer("an origami blossom folded from a glossy photograph"), answer()])
    c = sym.choose_symbol(llm, LYRICS, tmp_path)
    assert "phone case" in c.symbol and len(llm.prompts) == 2
    for bad in ("an abstract geometric form", "a metal sculpture of a heart"):
        llm = FakeLlm([answer(bad), answer()])
        assert "phone case" in sym.choose_symbol(llm, LYRICS, tmp_path).symbol


def test_the_choice_prompt_asks_for_a_recognisable_everyday_object(tmp_path):
    llm = FakeLlm([answer()])
    sym.choose_symbol(llm, LYRICS, tmp_path)
    p = llm.prompts[0].lower()
    assert "recognisable" in p and "origami" in p and "weathered key" in p
