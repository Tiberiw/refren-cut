"""Client for the Remotion render service (services/render)."""

from pathlib import Path

import httpx

from config import API_BASE, RENDER_URL
from models import Project

TIMEOUT = 720.0  # a render may be tried twice by the service (~2.5 min each on a slow laptop) plus queue time


class RenderError(RuntimeError):
    pass


def render_clip(project: Project, out_path: Path) -> Path:
    """Render `project` to `out_path` (via <name>.tmp.mp4, renamed when done, so a half-written file is never served)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(f"{out_path.stem}.tmp{out_path.suffix}")
    body = {
        "project": project.model_dump(mode="json"),
        "assetBase": f"{API_BASE}/files/{project.job_id}",
        "fontBase": f"{API_BASE}/fonts",
        "outPath": str(tmp.resolve()),
    }
    try:
        r = httpx.post(f"{RENDER_URL}/render", json=body, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        raise RenderError(f"Render service not reachable at {RENDER_URL}: {e}") from e
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code != 200 or not data.get("ok"):
        raise RenderError(f"Render service failed: {data.get('error') or r.text[:300]}")
    if not tmp.exists():
        raise RenderError(f"Render service reported success but {tmp.name} is missing")
    tmp.replace(out_path)
    return out_path
