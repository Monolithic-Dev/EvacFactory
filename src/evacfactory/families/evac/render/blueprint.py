"""Blueprint style renderer (white lines on #1F4E9C blue background)."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image

from evacfactory.core.hashing import sha256_bytes
from evacfactory.core.io import ensure_dir
from evacfactory.core.plugin import RenderResult
from evacfactory.core.schemas import SceneSpec, Style
from evacfactory.families.evac.render.cad import render_cad

BLUEPRINT_BG = (31, 78, 156)  # #1F4E9C


def render_blueprint(
    scene: SceneSpec,
    out_dir: Path,
    *,
    resolution_long_side: int | None = None,
    referenced_ids: set[str] | None = None,
    content_addressed: bool = True,
) -> RenderResult:
    """Render `scene` in blueprint style (white lines on #1F4E9C)."""
    res = render_cad(
        scene,
        out_dir,
        resolution_long_side=resolution_long_side,
        referenced_ids=referenced_ids,
        content_addressed=False,
    )
    arr = np.asarray(Image.open(res.image_path).convert("RGB"), dtype=np.uint8).copy()
    is_white = (arr[:, :, 0] > 235) & (arr[:, :, 1] > 235) & (arr[:, :, 2] > 235)
    is_black = (arr[:, :, 0] < 40) & (arr[:, :, 1] < 40) & (arr[:, :, 2] < 40)
    arr[is_white] = BLUEPRINT_BG
    arr[is_black] = (255, 255, 255)

    img = Image.fromarray(arr, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=6, pnginfo=None)
    png_bytes = buf.getvalue()
    sha = sha256_bytes(png_bytes)

    if content_addressed:
        img_path = out_dir / "images" / sha[:2] / f"{sha}.png"
        ensure_dir(img_path.parent)
        img_path.write_bytes(png_bytes)
        res.image_path.unlink(missing_ok=True)
    else:
        img_path = res.image_path
        img_path.write_bytes(png_bytes)

    meta = res.render_meta.model_copy(update={"image_sha256": sha, "style": Style.BLUEPRINT})
    return RenderResult(image_path=img_path, image_sha256=sha, render_meta=meta)
