from captions import build_lines
from models import WordTiming


def _w(w, s, line, d=0.3):
    return WordTiming(w=w, start=s, end=s + d, line=line)


WORDS = (
    [_w(w, 48.0 + i * 0.4, 0) for i, w in enumerate("Ține-mă aproape în noaptea asta".split())]   # 5 words
    + [_w(w, 51.0 + i * 0.4, 1) for i, w in enumerate("Tonight we dance".split())]              # 3 words
    + [_w("Șoaptă", 54.0, 2)]                                                                   # 1 word
    + [_w(w, 56.0 + i * 0.4, 3) for i, w in enumerate("până dimineața".split())]                 # 2 words
)


def test_lines_are_2_to_4_words_unless_the_lyric_line_is_shorter():
    lines = build_lines(WORDS, 47.2, 77.2)
    sizes = [len(l.words) for l in lines]
    assert sizes == [3, 2, 3, 1, 2]


def test_times_are_clip_time_and_text_unchanged():
    lines = build_lines(WORDS, 47.2, 77.2)
    assert lines[0].words[0].w == "Ține-mă" and abs(lines[0].words[0].start - 0.8) < 1e-9
    assert [w.w for w in lines[2].words] == ["Tonight", "we", "dance"]
    assert lines[0].y == 0.72 and len({l.id for l in lines}) == len(lines)


def test_gap_breaks_a_line():
    words = [_w("a", 10.0, 0), _w("b", 10.4, 0), _w("c", 11.6, 0), _w("d", 12.0, 0)]
    assert [[w.w for w in l.words] for l in build_lines(words, 9.0, 20.0)] == [["a", "b"], ["c", "d"]]


def test_words_cut_by_clip_edges_are_dropped():
    lines = build_lines(WORDS, 48.5, 51.5)
    ws = [w.w for l in lines for w in l.words]
    assert "Ține-mă" not in ws and "Tonight" in ws and "we" not in ws  # "we" ends at 51.7
