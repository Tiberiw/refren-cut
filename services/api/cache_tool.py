"""Share the cross-job cache (proxies, song structure, vocals, word timings, footage analysis) between laptops.

    uv run python cache_tool.py pack refrencut-cache.zip     # on the laptop that has it
    uv run python cache_tool.py unpack refrencut-cache.zip   # on the other laptop (same library/ footage files)
    uv run python cache_tool.py seed <job_id>                # put a finished job's proxies into the cache

Entries are keyed by file content, so they are only used for the exact same footage and song files.
"""

import sys
import zipfile
from pathlib import Path

import config
import pipeline


def _cache() -> Path:
    return config.OUT / "cache"


def pack(zip_path: Path) -> int:
    """Zip out/cache (no compression: video doesn't shrink). Half-written .tmp files are skipped."""
    root = _cache()
    files = [p for p in sorted(root.rglob("*")) if p.is_file() and ".tmp" not in p.name] if root.is_dir() else []
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as zf:
        for p in files:
            zf.write(p, p.relative_to(root).as_posix())
    return len(files)


def unpack(zip_path: Path) -> int:
    """Extract into out/cache; files already there are kept; paths that escape the cache are refused."""
    root = _cache().resolve()
    n = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            dst = (root / info.filename).resolve()
            if not dst.is_relative_to(root):
                print(f"skipped (outside the cache): {info.filename}")
                continue
            if dst.is_file() and dst.stat().st_size == info.file_size:
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".unpack.tmp")
            with zf.open(info) as src, tmp.open("wb") as out:
                while chunk := src.read(1 << 20):
                    out.write(chunk)
            tmp.replace(dst)
            n += 1
    return n


def seed(job_id: str) -> int:
    """Link a finished job's proxies into the proxy cache (keyed by its original footage files)."""
    footage = config.DATA / job_id / "footage"
    proxies = config.OUT / job_id / "proxies"
    cache = _cache() / "proxies"
    cache.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in sorted(footage.iterdir()) if footage.is_dir() else []:
        proxy = proxies / f"{f.stem}.mp4"
        target = cache / f"{pipeline.footage_key(f)}.mp4"
        if proxy.is_file() and not target.is_file():
            pipeline.link_or_copy(proxy, target)
            n += 1
    return n


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("pack", "unpack", "seed"):
        print(__doc__)
        return 2
    cmd, arg = argv
    if cmd == "pack":
        print(f"packed {pack(Path(arg))} files into {arg}")
    elif cmd == "unpack":
        print(f"unpacked {unpack(Path(arg))} new files into {_cache()}")
    else:
        print(f"seeded {seed(arg)} proxies from job {arg}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
