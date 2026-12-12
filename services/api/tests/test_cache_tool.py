import zipfile
from dataclasses import replace

import pytest

import cache_tool
import config
import pipeline


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUT", tmp_path / "out")
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    return tmp_path / "out"


def _fill_cache(out):
    for rel, body in {"proxies/a1.mp4": b"proxy", "shots/k.json": b"[]", "song/s.json": b"{}"}.items():
        p = out / "cache" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)


def test_pack_then_unpack_on_another_laptop(out, tmp_path, monkeypatch):
    _fill_cache(out)
    z = tmp_path / "refrencut-cache.zip"
    assert cache_tool.pack(z) == 3
    other = tmp_path / "other" / "out"
    monkeypatch.setattr(config, "OUT", other)
    assert cache_tool.unpack(z) == 3
    assert (other / "cache" / "proxies" / "a1.mp4").read_bytes() == b"proxy"
    assert cache_tool.unpack(z) == 0  # already there: nothing copied twice


def test_pack_skips_half_written_tmp_files(out, tmp_path):
    _fill_cache(out)
    (out / "cache" / "proxies" / "a1.1234abcd.tmp.mp4").write_bytes(b"half")
    z = tmp_path / "c.zip"
    cache_tool.pack(z)
    assert not any(".tmp" in n for n in zipfile.ZipFile(z).namelist())


def test_unpack_refuses_paths_outside_the_cache(out, tmp_path):
    z = tmp_path / "evil.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("../../escaped.txt", "x")
        zf.writestr("proxies/ok.mp4", "ok")
    assert cache_tool.unpack(z) == 1
    assert not (tmp_path / "escaped.txt").exists() and not (out / "escaped.txt").exists()


def test_seed_from_a_finished_job_makes_the_next_job_skip_proxies(out):
    job = "old"
    (config.DATA / job / "footage").mkdir(parents=True)
    (config.DATA / job / "footage" / "clip.mp4").write_bytes(b"original footage" * 100)
    (out / job / "proxies").mkdir(parents=True)
    (out / job / "proxies" / "clip.mp4").write_bytes(b"its proxy")
    assert cache_tool.seed(job) == 1

    made = []

    def make_proxy(src, dst):
        made.append(src)
        dst.write_bytes(b"new")
        return dst

    s = replace(_stub_services(), make_proxy=make_proxy)
    proxies, hits = pipeline.prepare_proxies(s, [config.DATA / job / "footage" / "clip.mp4"], out / "new" / "proxies")
    assert hits == 1 and made == [] and proxies[0].read_bytes() == b"its proxy"


def _stub_services():
    from test_pipeline import Calls, fake_services
    return fake_services(Calls())
