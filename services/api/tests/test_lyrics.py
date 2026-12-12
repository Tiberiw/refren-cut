from lyrics import lines, normalise, repeated_block


def test_normalise_cedilla():
    assert normalise("ŞŢşţ") == "ȘȚșț"


def test_normalise_keeps_english_and_other_letters():
    assert normalise("Tonight we're dancing, mă") == "Tonight we're dancing, mă"


def test_lines_skip_blank_and_strip():
    assert lines("a\n\n  b  \n") == ["a", "b"]


def test_lines_drop_section_labels():
    text = "[Refren]\nȚine-mă aproape\nStrofa 1:\nVerse 2\nChorus\n(Pre-chorus)\nRefren x2\nHook:\nNoaptea e a noastră"
    assert lines(text) == ["Ține-mă aproape", "Noaptea e a noastră"]


def test_lines_drop_compound_labels():
    text = "Intro hook:\nToate zilele\nPre-Chorus 2:\nOutro / Refren\nVerse 1 (x2):\nLasă-mă"
    assert lines(text) == ["Toate zilele", "Lasă-mă"]


def test_lines_keep_a_sung_line_starting_with_a_label_word():
    assert lines("Hook me up tonight\nIntro in viața mea") == ["Hook me up tonight", "Intro in viața mea"]


def test_lines_drop_trailing_repeat_marker():
    assert lines("Ține-mă aproape (x2)\nDance with me x3\nLa la la ×2") == [
        "Ține-mă aproape", "Dance with me", "La la la"]


def test_lines_keep_sung_words_that_look_like_labels():
    # a real lyric line that merely contains the word "refren" stays
    assert lines("Cântăm refrenul toată noaptea") == ["Cântăm refrenul toată noaptea"]


def test_repeated_block_finds_chorus():
    assert repeated_block(["v1", "c1", "c2", "v2", "c1", "c2"]) == (1, 2)


def test_repeated_block_prefers_most_repeated():
    ls = ["a", "b", "x", "y", "a", "b", "x", "y", "z", "x", "y"]
    assert repeated_block(ls) == (2, 3)


def test_repeated_block_none_when_nothing_repeats():
    assert repeated_block(["a", "b", "c"]) is None
