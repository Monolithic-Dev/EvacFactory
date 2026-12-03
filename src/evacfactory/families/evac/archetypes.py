"""Floor-plan corridor archetypes (Tier 0: double_loaded, cross)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from evacfactory.core.constants import CORRIDOR_WIDTH_CELLS, MIN_ROOM_CELLS


@dataclass(frozen=True)
class Rect:
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def w(self) -> int:
        return self.x1 - self.x0

    @property
    def h(self) -> int:
        return self.y1 - self.y0

    @property
    def area(self) -> int:
        return self.w * self.h


def double_loaded(w: int, h: int, rng: Any) -> tuple[list[Rect], list[Rect]]:
    """One horizontal corridor centred within +-20% of vertical middle, with free rects above/below."""
    ch = int(rng.integers(CORRIDOR_WIDTH_CELLS[0], CORRIDOR_WIDTH_CELLS[1] + 1))
    min_y0 = MIN_ROOM_CELLS
    max_y0 = h - MIN_ROOM_CELLS - ch
    if max_y0 < min_y0:
        raise ValueError(f"Footprint height {h} too small for double_loaded")

    mid = (h - ch) / 2.0
    jitter = int(round((rng.uniform(-0.2, 0.2)) * h))
    cy0 = max(min_y0, min(max_y0, int(round(mid)) + jitter))
    cy1 = cy0 + ch

    corridors = [Rect(0, cy0, w, cy1)]
    free_rects = [Rect(0, 0, w, cy0), Rect(0, cy1, w, h)]
    return corridors, free_rects


def cross(w: int, h: int, rng: Any) -> tuple[list[Rect], list[Rect]]:
    """Crossing horizontal and vertical corridors with 4 free quadrants (non-overlapping)."""
    ch = int(rng.integers(CORRIDOR_WIDTH_CELLS[0], CORRIDOR_WIDTH_CELLS[1] + 1))
    cw = int(rng.integers(CORRIDOR_WIDTH_CELLS[0], CORRIDOR_WIDTH_CELLS[1] + 1))

    min_y0, max_y0 = MIN_ROOM_CELLS, h - MIN_ROOM_CELLS - ch
    min_x0, max_x0 = MIN_ROOM_CELLS, w - MIN_ROOM_CELLS - cw
    if max_y0 < min_y0 or max_x0 < min_x0:
        raise ValueError(f"Footprint ({w}x{h}) too small for cross")

    cy0 = max(min_y0, min(max_y0, int(round((h - ch) / 2.0 + rng.uniform(-0.15, 0.15) * h))))
    cy1 = cy0 + ch
    cx0 = max(min_x0, min(max_x0, int(round((w - cw) / 2.0 + rng.uniform(-0.15, 0.15) * w))))
    cx1 = cx0 + cw

    corridors = [
        Rect(0, cy0, w, cy1),
        Rect(cx0, 0, cx1, cy0),
        Rect(cx0, cy1, cx1, h),
    ]
    free_rects = [
        Rect(0, 0, cx0, cy0),
        Rect(cx1, 0, w, cy0),
        Rect(0, cy1, cx0, h),
        Rect(cx1, cy1, w, h),
    ]
    return corridors, free_rects


def ring(w: int, h: int, rng: Any) -> tuple[list[Rect], list[Rect]]:
    """Rectangular ring corridor wrapping an inner core, with 4 outer free rects."""
    cw = int(rng.integers(CORRIDOR_WIDTH_CELLS[0], CORRIDOR_WIDTH_CELLS[1] + 1))
    ch = int(rng.integers(CORRIDOR_WIDTH_CELLS[0], CORRIDOR_WIDTH_CELLS[1] + 1))
    margin_x = max(MIN_ROOM_CELLS, w // 4)
    margin_y = max(MIN_ROOM_CELLS, h // 4)
    ix0, iy0 = margin_x, margin_y
    ix1, iy1 = w - margin_x, h - margin_y
    if ix1 - ix0 < MIN_ROOM_CELLS + 2 * cw or iy1 - iy0 < MIN_ROOM_CELLS + 2 * ch:
        return double_loaded(w, h, rng)

    corridors = [
        Rect(ix0, iy0, ix1, iy0 + ch),  # top ring
        Rect(ix0, iy1 - ch, ix1, iy1),  # bottom ring
        Rect(ix0, iy0 + ch, ix0 + cw, iy1 - ch),  # left ring
        Rect(ix1 - cw, iy0 + ch, ix1, iy1 - ch),  # right ring
    ]
    free_rects = [
        Rect(ix0 + cw, iy0 + ch, ix1 - cw, iy1 - ch),  # core
        Rect(0, 0, w, iy0),  # outer top
        Rect(0, iy1, w, h),  # outer bottom
        Rect(0, iy0, ix0, iy1),  # outer left
        Rect(ix1, iy0, w, iy1),  # outer right
    ]
    return corridors, free_rects


ARCHETYPES: dict[str, Callable[[int, int, Any], tuple[list[Rect], list[Rect]]]] = {
    "double_loaded": double_loaded,
    "cross": cross,
    "ring": ring,
}
