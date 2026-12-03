"""Sketch style renderer (seeded sinusoidal wall jitter <= 0.12*px_per_cell)."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image

from evacfactory.core.hashing import sha256_bytes
from evacfactory.core.io import ensure_dir
from evacfactory.core.plugin import RenderResult
from evacfactory.core.rng import make_streams
from evacfactory.core.schemas import SceneSpec, Style
from evacfactory.families.evac.render.cad import render_cad


def render_sketch(
    scene: SceneSpec,
    out_dir: Path,
    *,
    resolution_long_side: int | None = None,
    referenced_ids: set[str] | None = None,
    content_addressed: bool = True,
) -> RenderResult:
    """Render `scene` in sketch style with seeded sinusoidal jitter."""
    res = render_cad(
        scene,
        out_dir,
        resolution_long_side=resolution_long_side,
        referenced_ids=referenced_ids,
        content_addressed=False,
    )
    streams = make_streams(scene.seed)
    phase = float(streams.render.uniform(0.0, 2.0 * np.pi))
    amp = min(1.5, 0.12 * res.render_meta.px_per_cell)

    arr = np.asarray(Image.open(res.image_path).convert("RGB"), dtype=np.uint8)
    h, w, _ = arr.shape
    out = arr.copy()
    # Apply subtle row-wise sinusoidal shift in plan area only (above legend)
    plan_h = int(h * 0.85)
    for y in range(plan_h):
        dx = int(round(amp * np.sin(0.08 * y + phase)))
        if dx != 0:
            out[y] = np.roll(arr[y], dx, axis=0)

    img = Image.fromarray(out, mode="RGB")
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

    meta = res.render_meta.model_copy(update={"image_sha256": sha, "style": Style.SKETCH})
    return RenderResult(image_path=img_path, image_sha256=sha, render_meta=meta)
