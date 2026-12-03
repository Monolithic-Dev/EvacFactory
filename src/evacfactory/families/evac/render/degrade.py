"""Seeded image degradation pipeline (Levels 0, 1, 2)."""

from __future__ import annotations

import io
from typing import Any

import numpy as np
from PIL import Image, ImageFilter


def apply_degradation(img: Image.Image, level: int, rng: Any) -> Image.Image:
    """Apply seeded visual degradation. Level 0 returns image unchanged."""
    if level == 0:
        return img
    if level not in (1, 2):
        raise NotImplementedError(f"Degradation level {level} is unaudited / not implemented")

    arr = np.asarray(img.convert("RGB"), dtype=np.float32)

    # Level 1: Gaussian noise sigma=3
    noise = rng.normal(0.0, 3.0, size=arr.shape)
    arr = np.clip(arr + noise, 0.0, 255.0)
    out = Image.fromarray(arr.astype(np.uint8), mode="RGB")

    # Level 1: Rotation +-2 deg with white fill
    angle = float(rng.uniform(-2.0, 2.0))
    out = out.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=(255, 255, 255))

    if level == 2:
        # Level 2: Gaussian blur sigma=0.8 px + linear brightness gradient <=12%
        out = out.filter(ImageFilter.GaussianBlur(radius=0.8))
        arr2 = np.asarray(out, dtype=np.float32)
        h, w, _ = arr2.shape
        g_strength = float(rng.uniform(0.04, 0.12))
        grad = np.linspace(1.0 - g_strength, 1.0, w, dtype=np.float32)[None, :, None]
        arr2 = np.clip(arr2 * grad, 0.0, 255.0)
        out = Image.fromarray(arr2.astype(np.uint8), mode="RGB")

    # JPEG round-trip (q=70 for level 1, q=55 for level 2)
    q = 70 if level == 1 else 55
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=q)
    buf.seek(0)
    return Image.open(buf).convert("RGB")
