"""Image degradation pipeline (Tier 0 = identity; Tiers 1-2 added in Phase 7)."""

from __future__ import annotations

from typing import Any

from PIL import Image


def apply_degradation(img: Image.Image, level: int, rng: Any) -> Image.Image:
    """Apply seeded visual degradation. Level 0 returns image unchanged."""
    if level == 0:
        return img
    raise NotImplementedError(f"Degradation level {level} is implemented in Phase 7")
